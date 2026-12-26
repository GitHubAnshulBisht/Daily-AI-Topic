import json
import logging
import random
import time
from typing import Any, Callable

from google import genai
from google.genai import errors, types

from pipeline.models import PipelineConfig


logger = logging.getLogger(__name__)
GEMINI_REQUEST_TIMEOUT_MS = 300_000


class LLMError(RuntimeError):
    """Raised when both primary and fallback model calls fail."""


def _is_retryable_error(exc: Exception) -> bool:
    if isinstance(exc, errors.APIError):
        return exc.code in (429, 500, 502, 503, 504)
    msg = str(exc).lower()
    return "429" in msg or "resource_exhausted" in msg or "rate limit" in msg or "timeout" in msg or "timed out" in msg


def _strip_json_fences(text: str) -> str:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    return cleaned


class GeminiClient:
    """Wrapper around google-genai with exponential backoff and model fallback."""

    def __init__(
        self,
        config: PipelineConfig,
        client: Any | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
        rand_fn: Callable[[], float] = random.random,
    ) -> None:
        self._config = config
        self._sleep = sleep_fn
        self._rand = rand_fn
        if client is not None:
            self._client = client
        else:
            if not config.gemini_api_key:
                raise LLMError("GEMINI_API_KEY is not set in environment or .env")
            self._client = genai.Client(
                api_key=config.gemini_api_key,
                http_options=types.HttpOptions(
                    timeout=GEMINI_REQUEST_TIMEOUT_MS,
                    retry_options=types.HttpRetryOptions(attempts=1),
                ),
            )

    def _call_once(self, model: str, system_instruction: str, prompt: str) -> dict[str, Any]:
        started_at = time.monotonic()
        logger.info("Gemini request started: model=%s", model)
        try:
            response = self._client.models.generate_content(
                model=model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    response_mime_type="application/json",
                    temperature=0.2,
                ),
            )
        except Exception:
            logger.exception(
                "Gemini request failed: model=%s elapsed_seconds=%.1f",
                model,
                time.monotonic() - started_at,
            )
            raise
        logger.info(
            "Gemini request completed: model=%s elapsed_seconds=%.1f",
            model,
            time.monotonic() - started_at,
        )
        raw_text = _strip_json_fences(response.text or "")
        if not raw_text:
            raise LLMError(f"Empty response from model {model}")
        return json.loads(raw_text)

    def _call_with_backoff(self, model: str, system_instruction: str, prompt: str) -> dict[str, Any]:
        rl = self._config.rate_limits
        started_at = time.monotonic()
        deadline = started_at + rl.max_retry_elapsed_seconds
        delay = rl.initial_backoff_seconds
        last_exc: Exception | None = None

        for attempt in range(rl.max_retries + 1):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise LLMError(
                    f"Model {model} exceeded retry time budget of {rl.max_retry_elapsed_seconds:.0f} seconds"
                ) from last_exc
            try:
                if rl.request_delay_seconds > 0 and attempt == 0:
                    self._sleep(min(rl.request_delay_seconds, remaining))
                if time.monotonic() >= deadline:
                    raise LLMError(
                        f"Model {model} exceeded retry time budget of {rl.max_retry_elapsed_seconds:.0f} seconds"
                    ) from last_exc
                return self._call_once(model, system_instruction, prompt)
            except Exception as exc:
                last_exc = exc
                if not _is_retryable_error(exc) or attempt >= rl.max_retries:
                    raise
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise LLMError(
                        f"Model {model} exceeded retry time budget of {rl.max_retry_elapsed_seconds:.0f} seconds"
                    ) from exc
                jitter = rl.jitter_seconds * self._rand()
                wait_for = min(delay + jitter, rl.max_backoff_seconds, remaining)
                logger.warning(
                    "Retrying Gemini request: model=%s attempt=%d/%d wait_seconds=%.1f budget_remaining_seconds=%.1f error=%s",
                    model,
                    attempt + 1,
                    rl.max_retries + 1,
                    wait_for,
                    remaining,
                    exc,
                )
                self._sleep(wait_for)
                delay = min(delay * 2.0, rl.max_backoff_seconds)

        raise LLMError(f"Model {model} failed: {last_exc}")

    def generate_json(
        self,
        prompt: str,
        system_instruction: str,
        primary_model: str,
        fallback_model: str | None = None,
    ) -> tuple[dict[str, Any], str]:
        """Call primary_model with backoff; fall back to fallback_model on failure."""
        try:
            data = self._call_with_backoff(primary_model, system_instruction, prompt)
            return data, primary_model
        except Exception as primary_exc:
            if not fallback_model or fallback_model == primary_model:
                raise LLMError(f"Primary model {primary_model} failed: {primary_exc}") from primary_exc
            try:
                data = self._call_with_backoff(fallback_model, system_instruction, prompt)
                return data, fallback_model
            except Exception as fallback_exc:
                raise LLMError(
                    f"Both {primary_model} ({primary_exc}) and fallback {fallback_model} ({fallback_exc}) failed"
                ) from fallback_exc
