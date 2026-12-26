from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ModelConfig:
    writer: str
    checker: str
    ranking: str
    fallback: str


@dataclass(frozen=True)
class RateLimitConfig:
    max_retries: int
    initial_backoff_seconds: float
    max_backoff_seconds: float
    jitter_seconds: float
    request_delay_seconds: float
    max_retry_elapsed_seconds: float = 900.0


@dataclass(frozen=True)
class PathsConfig:
    concepts_dir: Path
    sources_file: Path
    lessons_dir: Path
    exports_dir: Path
    schema_file: Path
    feed_health_file: Path | None = None
    diagrams_dir: Path | None = None


@dataclass(frozen=True)
class PipelineSettings:
    max_source_chars: int
    fetch_timeout_seconds: float
    similarity_threshold: float
    lesson_version: str
    tracks: tuple[str, ...] = ("genai", "agentic-ai", "ai-models", "azure-aws-data-ai")
    nightly_max_per_track: int = 1
    news_weekdays_utc: tuple[int, ...] = (1, 4)
    feed_stale_days: int = 7


@dataclass(frozen=True)
class PipelineConfig:
    models: ModelConfig
    rate_limits: RateLimitConfig
    pipeline: PipelineSettings
    paths: PathsConfig
    gemini_api_key: str = field(repr=False)


@dataclass(frozen=True)
class Concept:
    id: str
    track: str
    name: str
    aliases: list[str]
    level: str
    prerequisites: list[str]
    source_urls: list[str]


@dataclass(frozen=True)
class FeedItem:
    feed_id: str
    title: str
    url: str
    summary: str
    published: str = ""


@dataclass(frozen=True)
class SourceDocument:
    url: str
    title: str
    text: str


@dataclass
class CheckResult:
    status: str  # "pass" | "revised" | "skip"
    lesson: dict[str, Any] | None
    unsupported_claims: list[str] = field(default_factory=list)
    reason: str = ""
