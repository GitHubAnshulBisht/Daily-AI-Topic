from pathlib import Path
import pytest

from pipeline.validator import SchemaValidationError, validate_lesson

SCHEMA_PATH = Path(__file__).resolve().parents[2] / "schemas" / "lesson.schema.json"


def _valid_lesson() -> dict:
    return {
        "id": "agentic-ai__workflow-vs-agent__2026-12-25",
        "concept_id": "workflow-vs-agent",
        "track": "agentic-ai",
        "type": "concept",
        "title": "Workflows vs. Autonomous Agents",
        "what": "Workflows follow fixed code paths; agents decide their own steps.",
        "why": "Choosing workflows avoids unnecessary latency and cost.",
        "example": "df.filter('status = \"FAILED\"').show()",
        "when_not_to_use": "Do not use autonomous agents for fixed SQL ETL.",
        "azure_aws_mapping": {
            "azure": "Azure AI Foundry Agent Service vs Azure Data Factory",
            "aws": "Amazon Bedrock Agents vs AWS Step Functions",
        },
        "deeper": "Anthropic defines workflows vs agents by control flow.",
        "quiz": [
            {"question": "Q1", "options": ["A", "B", "C"], "answer_index": 0, "explanation": "A"},
            {"question": "Q2", "options": ["A", "B", "C"], "answer_index": 1, "explanation": "B"},
            {"question": "Q3", "options": ["A", "B", "C"], "answer_index": 2, "explanation": "C"},
        ],
        "source_urls": ["https://www.anthropic.com/engineering/building-effective-agents"],
        "published_on": "2026-12-25",
        "version": "1.0",
    }


def test_valid_lesson_passes():
    validate_lesson(_valid_lesson(), SCHEMA_PATH, allowed_domains=["anthropic.com"])


def test_missing_required_field_fails():
    lesson = _valid_lesson()
    del lesson["what"]
    with pytest.raises(SchemaValidationError):
        validate_lesson(lesson, SCHEMA_PATH)


def test_wrong_quiz_length_fails():
    lesson = _valid_lesson()
    lesson["quiz"] = lesson["quiz"][:2]
    with pytest.raises(SchemaValidationError):
        validate_lesson(lesson, SCHEMA_PATH)


def test_answer_index_out_of_range_fails():
    lesson = _valid_lesson()
    lesson["quiz"][0]["answer_index"] = 3
    with pytest.raises(SchemaValidationError):
        validate_lesson(lesson, SCHEMA_PATH)


def test_disallowed_source_domain_fails():
    lesson = _valid_lesson()
    lesson["source_urls"] = ["https://evil.example.com/blog"]
    with pytest.raises(SchemaValidationError):
        validate_lesson(lesson, SCHEMA_PATH, allowed_domains=["anthropic.com"])
