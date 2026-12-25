from datetime import datetime, timedelta, timezone
from pathlib import Path

from pipeline.feed_health import update_feed_health
from pipeline.models import (
    ModelConfig,
    PathsConfig,
    PipelineConfig,
    PipelineSettings,
    RateLimitConfig,
)
from pipeline.nightly import resolve_mode, run_nightly


def test_resolve_mode_2_days_news_5_days_concept():
    # Monday=0, Tuesday=1, Wednesday=2, Thursday=3, Friday=4, Saturday=5, Sunday=6
    mon = datetime(2026, 12, 21, 20, 30, tzinfo=timezone.utc)
    tue = datetime(2026, 12, 22, 20, 30, tzinfo=timezone.utc)
    fri = datetime(2026, 12, 25, 20, 30, tzinfo=timezone.utc)
    sat = datetime(2026, 12, 26, 20, 30, tzinfo=timezone.utc)

    assert resolve_mode("auto", now=mon) == "concept"
    assert resolve_mode("auto", now=tue) == "news"
    assert resolve_mode("auto", now=fri) == "news"
    assert resolve_mode("auto", now=sat) == "concept"
    assert resolve_mode("concept", now=tue) == "concept"


def test_feed_health_flags_7_day_empty_feed(tmp_path: Path):
    health_file = tmp_path / "feed_health.json"
    day0 = datetime(2026, 12, 1, 20, 30, tzinfo=timezone.utc)
    day6 = day0 + timedelta(days=6)
    day7 = day0 + timedelta(days=7)

    assert update_feed_health(health_file, {"f1": 5, "f2": 0}, now=day0, stale_days=7) == []
    assert update_feed_health(health_file, {"f1": 3, "f2": 0}, now=day6, stale_days=7) == []
    stale = update_feed_health(health_file, {"f1": 2, "f2": 0}, now=day7, stale_days=7)
    assert stale == ["f2"]


def test_nightly_caps_at_one_lesson_per_track(tmp_path: Path, monkeypatch):
    repo_root = Path(__file__).resolve().parents[2]
    concepts_dir = tmp_path / "concepts"
    concepts_dir.mkdir()
    for track in ("genai", "agentic-ai"):
        (concepts_dir / f"{track}.yaml").write_text(
            f"""track: {track}
concepts:
  - id: {track}-c1
    track: {track}
    name: {track} C1
    aliases: []
    level: foundational
    prerequisites: []
    source_urls: [https://anthropic.com/a]
  - id: {track}-c2
    track: {track}
    name: {track} C2
    aliases: []
    level: foundational
    prerequisites: []
    source_urls: [https://anthropic.com/b]
""",
            encoding="utf-8",
        )
    sources_file = tmp_path / "sources.yaml"
    sources_file.write_text("allowed_domains:\n  - anthropic.com\nfeeds: []\n", encoding="utf-8")

    cfg = PipelineConfig(
        models=ModelConfig("gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-3.5-flash-lite", "gemini-3.5-flash-lite"),
        rate_limits=RateLimitConfig(1, 0.0, 1.0, 0.0, 0.0),
        pipeline=PipelineSettings(
            max_source_chars=5000,
            fetch_timeout_seconds=5.0,
            similarity_threshold=0.72,
            lesson_version="1.0",
            tracks=("genai", "agentic-ai"),
            nightly_max_per_track=1,
            news_weekdays_utc=(1, 4),
            feed_stale_days=7,
        ),
        paths=PathsConfig(
            concepts_dir=concepts_dir,
            sources_file=sources_file,
            lessons_dir=tmp_path / "lessons",
            exports_dir=tmp_path / "exports",
            schema_file=repo_root / "schemas" / "lesson.schema.json",
            feed_health_file=tmp_path / "feed_health.json",
        ),
        gemini_api_key="test",
    )

    monkeypatch.setattr("pipeline.nightly.build_static_site", lambda: tmp_path / "docs")
    monkeypatch.setattr(
        "pipeline.cli.fetch_url_document",
        lambda url, allowed_domains, timeout_seconds=20.0, max_chars=18000: __import__(
            "pipeline.models", fromlist=["SourceDocument"]
        ).SourceDocument(url=url, title="Doc", text="Source text"),
    )

    class FakeLLM:
        def generate_json(self, prompt, system_instruction, primary_model, fallback_model=None):
            if "Create one lesson" in prompt:
                cid = "genai-c1" if "genai-c1" in prompt else "agentic-ai-c1"
                track = "genai" if cid.startswith("genai") else "agentic-ai"
                lesson = {
                    "id": f"{track}__{cid}__2026-12-26",
                    "concept_id": cid,
                    "track": track,
                    "type": "concept",
                    "title": cid,
                    "what": "What",
                    "why": "Why",
                    "example": "SELECT 1;",
                    "when_not_to_use": "Never",
                    "azure_aws_mapping": {"azure": "Azure", "aws": "AWS"},
                    "deeper": "Deeper",
                    "quiz": [
                        {"question": "Q1", "options": ["A", "B", "C"], "answer_index": 0, "explanation": "A"},
                        {"question": "Q2", "options": ["A", "B", "C"], "answer_index": 1, "explanation": "B"},
                        {"question": "Q3", "options": ["A", "B", "C"], "answer_index": 2, "explanation": "C"},
                    ],
                    "source_urls": ["https://anthropic.com/a"],
                    "published_on": "2026-12-26",
                    "version": "1.0",
                }
                return lesson, primary_model
            return {"status": "pass", "unsupported_claims": [], "reason": "ok"}, primary_model

    summary = run_nightly(cfg, mode="concept", llm=FakeLLM())
    assert len(summary["generated"]["genai"]) == 1
    assert len(summary["generated"]["agentic-ai"]) == 1
