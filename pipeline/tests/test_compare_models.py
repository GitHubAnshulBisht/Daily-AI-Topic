from pathlib import Path

from pipeline.compare_models import run_model_comparison
from pipeline.models import (
    ModelConfig,
    PathsConfig,
    PipelineConfig,
    PipelineSettings,
    RateLimitConfig,
    SourceDocument,
)


def test_model_comparison_generates_report(tmp_path: Path, monkeypatch):
    repo_root = Path(__file__).resolve().parents[2]
    concepts_dir = tmp_path / "concepts"
    concepts_dir.mkdir()
    (concepts_dir / "agentic-ai.yaml").write_text(
        """track: agentic-ai
concepts:
  - id: c1
    track: agentic-ai
    name: Concept One
    aliases: []
    level: foundational
    prerequisites: []
    source_urls: [https://anthropic.com/one]
  - id: c2
    track: agentic-ai
    name: Concept Two
    aliases: []
    level: foundational
    prerequisites: []
    source_urls: [https://anthropic.com/two]
""",
        encoding="utf-8",
    )
    sources_file = tmp_path / "sources.yaml"
    sources_file.write_text("allowed_domains:\n  - anthropic.com\nfeeds: []\n", encoding="utf-8")

    cfg = PipelineConfig(
        models=ModelConfig("gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-3.5-flash-lite", "gemini-3.5-flash-lite"),
        rate_limits=RateLimitConfig(1, 0.0, 1.0, 0.0, 0.0),
        pipeline=PipelineSettings(5000, 5.0, 0.72, "1.0"),
        paths=PathsConfig(
            concepts_dir=concepts_dir,
            sources_file=sources_file,
            lessons_dir=tmp_path / "lessons",
            exports_dir=tmp_path / "exports",
            schema_file=repo_root / "schemas" / "lesson.schema.json",
        ),
        gemini_api_key="test",
    )

    monkeypatch.setattr(
        "pipeline.compare_models.fetch_url_document",
        lambda url, allowed_domains, timeout_seconds=20.0, max_chars=18000: SourceDocument(
            url=url, title="Doc", text="Source text about concept."
        ),
    )

    class FakeLLM:
        def generate_json(self, prompt, system_instruction, primary_model, fallback_model=None):
            if "Create one lesson" in prompt:
                cid = "c1" if "Concept ID: c1" in prompt else "c2"
                lesson = {
                    "id": f"agentic-ai__{cid}__2026-12-26",
                    "concept_id": cid,
                    "track": "agentic-ai",
                    "type": "concept",
                    "title": f"Title {cid}",
                    "what": "Short grounded explanation.",
                    "why": "Matters in production.",
                    "example": "SELECT 1;",
                    "when_not_to_use": "Never for simple ETL.",
                    "azure_aws_mapping": {"azure": "Azure AI", "aws": "Bedrock"},
                    "deeper": "Extra details.",
                    "quiz": [
                        {"question": "Q1", "options": ["A", "B", "C"], "answer_index": 0, "explanation": "A"},
                        {"question": "Q2", "options": ["A", "B", "C"], "answer_index": 1, "explanation": "B"},
                        {"question": "Q3", "options": ["A", "B", "C"], "answer_index": 2, "explanation": "C"},
                    ],
                    "source_urls": ["https://anthropic.com/one"],
                    "published_on": "2026-12-26",
                    "version": "1.0",
                }
                return lesson, primary_model
            return {"status": "pass", "unsupported_claims": [], "reason": "ok"}, primary_model

    report_path = tmp_path / "exports" / "compare.md"
    results = run_model_comparison(
        config=cfg,
        baseline_model="gemini-3.8-flash",
        candidate_model="gemini-3.6-flash",
        track="agentic-ai",
        samples=2,
        output_path=report_path,
        llm=FakeLLM(),
    )

    assert len(results["gemini-3.8-flash"]) == 2
    assert len(results["gemini-3.6-flash"]) == 2
    assert report_path.exists()
    content = report_path.read_text(encoding="utf-8")
    assert "gemini-3.8-flash" in content
    assert "gemini-3.6-flash" in content
    assert "2/2" in content
