import json
import logging
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from pipeline.cli import run_pipeline
from pipeline.llm_client import GEMINI_REQUEST_TIMEOUT_MS, GeminiClient, LLMError
from pipeline.models import (
    ModelConfig,
    PathsConfig,
    PipelineConfig,
    PipelineSettings,
    RateLimitConfig,
)


def _make_config(tmp_path: Path) -> PipelineConfig:
    repo_root = Path(__file__).resolve().parents[2]
    return PipelineConfig(
        models=ModelConfig(
            writer="gemini-3.8-flash",
            checker="gemini-3.5-flash-lite",
            ranking="gemini-3.5-flash-lite",
            fallback="gemini-3.5-flash-lite",
        ),
        rate_limits=RateLimitConfig(
            max_retries=10,
            initial_backoff_seconds=1.5,
            max_backoff_seconds=300.0,
            jitter_seconds=0.0,
            request_delay_seconds=0.0,
            max_retry_elapsed_seconds=900.0,
        ),
        pipeline=PipelineSettings(
            max_source_chars=5000,
            fetch_timeout_seconds=5.0,
            similarity_threshold=0.72,
            lesson_version="1.0",
        ),
        paths=PathsConfig(
            concepts_dir=tmp_path / "concepts",
            sources_file=tmp_path / "sources.yaml",
            lessons_dir=tmp_path / "lessons",
            exports_dir=tmp_path / "exports",
            schema_file=repo_root / "schemas" / "lesson.schema.json",
        ),
        gemini_api_key="test-key",
    )


def test_gemini_client_configures_request_timeout(tmp_path: Path, monkeypatch):
    cfg = _make_config(tmp_path)
    captured = {}

    def fake_client(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace()

    monkeypatch.setattr("pipeline.llm_client.genai.Client", fake_client)
    GeminiClient(cfg)

    assert captured["http_options"].timeout == GEMINI_REQUEST_TIMEOUT_MS


def test_gemini_request_logs_duration(tmp_path: Path, caplog):
    cfg = _make_config(tmp_path)

    class FakeModels:
        def generate_content(self, model: str, contents: str, config=None):
            return SimpleNamespace(text='{"ok": true}')

    client = GeminiClient(cfg, client=SimpleNamespace(models=FakeModels()))

    with caplog.at_level(logging.INFO, logger="pipeline.llm_client"):
        data, _ = client.generate_json(
            prompt="hello",
            system_instruction="sys",
            primary_model=cfg.models.writer,
        )

    assert data == {"ok": True}
    assert "Gemini request started: model=gemini-3.8-flash" in caplog.text
    assert "Gemini request completed: model=gemini-3.8-flash elapsed_seconds=" in caplog.text


class _RateLimitError(Exception):
    def __str__(self) -> str:
        return "429 RESOURCE_EXHAUSTED"


def test_backoff_and_fallback_to_checker_model(tmp_path: Path):
    cfg = _make_config(tmp_path)
    calls: list[str] = []
    sleeps: list[float] = []

    class FakeModels:
        def generate_content(self, model: str, contents: str, config=None):
            calls.append(model)
            if model == "gemini-3.8-flash":
                raise _RateLimitError()
            return SimpleNamespace(text='{"ok": true}')

    fake_sdk = SimpleNamespace(models=FakeModels())
    client = GeminiClient(cfg, client=fake_sdk, sleep_fn=sleeps.append, rand_fn=lambda: 0.0)

    data, used_model = client.generate_json(
        prompt="hello",
        system_instruction="sys",
        primary_model=cfg.models.writer,
        fallback_model=cfg.models.fallback,
    )

    assert data == {"ok": True}
    assert used_model == "gemini-3.5-flash-lite"
    assert calls == ["gemini-3.8-flash"] * 11 + ["gemini-3.5-flash-lite"]
    assert sleeps == [1.5, 3.0, 6.0, 12.0, 24.0, 48.0, 96.0, 192.0, 300.0, 300.0]


def test_retries_stop_at_cumulative_time_budget(tmp_path: Path, monkeypatch):
    cfg = _make_config(tmp_path)
    cfg = replace(
        cfg,
        rate_limits=replace(cfg.rate_limits, max_retry_elapsed_seconds=3.0),
    )
    clock = [0.0]
    sleeps: list[float] = []
    calls: list[str] = []

    def fake_sleep(seconds: float) -> None:
        sleeps.append(seconds)
        clock[0] += seconds

    monkeypatch.setattr("pipeline.llm_client.time.monotonic", lambda: clock[0])

    class FakeModels:
        def generate_content(self, model: str, contents: str, config=None):
            calls.append(model)
            raise _RateLimitError()

    client = GeminiClient(
        cfg,
        client=SimpleNamespace(models=FakeModels()),
        sleep_fn=fake_sleep,
        rand_fn=lambda: 0.0,
    )

    with pytest.raises(LLMError, match="retry time budget"):
        client.generate_json(
            prompt="hello",
            system_instruction="sys",
            primary_model=cfg.models.writer,
        )

    assert calls == [cfg.models.writer, cfg.models.writer]
    assert sleeps == [1.5, 1.5]


def test_failed_lesson_does_not_stop_run(tmp_path: Path, monkeypatch):
    cfg = _make_config(tmp_path)
    (tmp_path / "concepts").mkdir()
    (tmp_path / "sources.yaml").write_text(
        "allowed_domains:\n  - anthropic.com\nfeeds: []\n",
        encoding="utf-8",
    )
    (tmp_path / "concepts" / "agentic-ai.yaml").write_text(
        """track: agentic-ai
concepts:
  - id: c1-fails
    track: agentic-ai
    name: First Fails
    aliases: []
    level: foundational
    prerequisites: []
    source_urls:
      - https://anthropic.com/bad
  - id: c2-succeeds
    track: agentic-ai
    name: Second Succeeds
    aliases: []
    level: foundational
    prerequisites: []
    source_urls:
      - https://anthropic.com/good
""",
        encoding="utf-8",
    )

    def fake_fetch(url, allowed_domains, timeout_seconds=20.0, max_chars=18000):
        from pipeline.models import SourceDocument
        if "bad" in url:
            raise RuntimeError("Simulated fetch failure")
        return SourceDocument(url=url, title="Good Doc", text="Workflows follow deterministic paths.")

    monkeypatch.setattr("pipeline.cli.fetch_url_document", fake_fetch)

    valid_lesson = {
        "id": "agentic-ai__c2-succeeds__2026-12-25",
        "concept_id": "c2-succeeds",
        "track": "agentic-ai",
        "type": "concept",
        "title": "Second Succeeds",
        "what": "Workflows follow deterministic paths.",
        "why": "Predictable execution.",
        "example": "SELECT 1;",
        "when_not_to_use": "Never when dynamic.",
        "azure_aws_mapping": {"azure": "Azure Functions", "aws": "AWS Step Functions"},
        "deeper": "Details from source.",
        "quiz": [
            {"question": "Q1", "options": ["A", "B", "C"], "answer_index": 0, "explanation": "A"},
            {"question": "Q2", "options": ["A", "B", "C"], "answer_index": 1, "explanation": "B"},
            {"question": "Q3", "options": ["A", "B", "C"], "answer_index": 2, "explanation": "C"},
        ],
        "source_urls": ["https://anthropic.com/good"],
        "published_on": "2026-12-25",
        "version": "1.0",
    }

    class FakeLLM:
        def generate_json(self, prompt, system_instruction, primary_model, fallback_model=None):
            if primary_model == cfg.models.writer:
                return dict(valid_lesson), primary_model
            return {"status": "pass", "unsupported_claims": [], "reason": "ok", "lesson": valid_lesson}, primary_model

    export_md = tmp_path / "exports" / "out.md"
    results = run_pipeline("agentic-ai", count=2, config=cfg, export_md_path=export_md, llm=FakeLLM())

    assert len(results) == 1
    assert results[0]["concept_id"] == "c2-succeeds"
    assert export_md.exists()
    assert "Second Succeeds" in export_md.read_text(encoding="utf-8")
