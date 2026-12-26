import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from pipeline.diagram_svg import render_diagram_svg, save_diagram_svg
from pipeline.validator import SchemaValidationError, validate_lesson

SCHEMA_FILE = Path(__file__).resolve().parents[2] / "schemas" / "lesson.schema.json"


def _sample_lesson(diagram=None, diagram_path=None):
    lesson = {
        "id": "agentic-ai__sample-topic__2026-12-27",
        "concept_id": "sample-topic",
        "track": "agentic-ai",
        "type": "concept",
        "title": "Sample Topic",
        "what": "What it is.",
        "why": "Why it matters.",
        "example": "SELECT 1;",
        "when_not_to_use": "Simple scripts.",
        "azure_aws_mapping": {"azure": "Azure AI Foundry", "aws": "AWS Bedrock"},
        "deeper": "Edge cases.",
        "quiz": [
            {"question": "Q1?", "options": ["A", "B", "C"], "answer_index": 0, "explanation": "Because A."},
            {"question": "Q2?", "options": ["A", "B", "C"], "answer_index": 1, "explanation": "Because B."},
            {"question": "Q3?", "options": ["A", "B", "C"], "answer_index": 2, "explanation": "Because C."},
        ],
        "source_urls": ["https://docs.aws.amazon.com/bedrock/"],
        "published_on": "2026-12-27",
        "version": "1.1",
    }
    if diagram is not None:
        lesson["diagram"] = diagram
    if diagram_path is not None:
        lesson["diagram_path"] = diagram_path
    return lesson


@pytest.mark.parametrize("layout", ["flow", "cycle", "branch", "layers"])
def test_render_diagram_svg_produces_valid_xml(layout: str):
    diagram = {
        "title": f"Test <{layout}> & Diagram",
        "layout": layout,
        "nodes": [
            {"id": "n1", "label": "Start & Input", "sublabel": "Query <user>", "role": "start"},
            {"id": "n2", "label": "Process A", "sublabel": "Step detail", "role": "process"},
            {"id": "n3", "label": "Check Gate", "sublabel": "Valid?", "role": "decision"},
            {"id": "n4", "label": "Final Output", "sublabel": "Done", "role": "end"},
        ],
        "edges": [
            {"from": "n1", "to": "n2", "label": "send"},
            {"from": "n2", "to": "n3", "label": "check"},
            {"from": "n3", "to": "n4", "label": "ok"},
            {"from": "n3", "to": "n2", "label": "retry"},
        ],
    }
    svg = render_diagram_svg(diagram)
    root = ET.fromstring(svg)
    assert root.tag.endswith("svg")
    assert "Test &lt;" in svg
    assert "Start &amp; Input" in svg


def test_save_diagram_svg_and_schema_validation(tmp_path: Path):
    diagram = {
        "title": "Prompt Chaining",
        "layout": "flow",
        "nodes": [
            {"id": "in", "label": "Input", "role": "start"},
            {"id": "llm", "label": "Model Call", "role": "process"},
            {"id": "out", "label": "Result", "role": "end"},
        ],
        "edges": [
            {"from": "in", "to": "llm"},
            {"from": "llm", "to": "out"},
        ],
    }
    lesson = _sample_lesson(diagram=diagram)
    rel_path = save_diagram_svg(lesson, tmp_path / "diagrams")
    assert rel_path == "diagrams/agentic-ai/agentic-ai__sample-topic__2026-12-27.svg"
    svg_file = tmp_path / rel_path
    assert svg_file.exists()
    ET.fromstring(svg_file.read_text(encoding="utf-8"))

    lesson["diagram_path"] = rel_path
    validate_lesson(lesson, SCHEMA_FILE)


def test_schema_still_accepts_lesson_without_diagram():
    validate_lesson(_sample_lesson(), SCHEMA_FILE)


def test_validator_rejects_dangling_edge_and_duplicate_nodes():
    bad_dup = _sample_lesson(
        diagram={
            "title": "Bad",
            "layout": "flow",
            "nodes": [
                {"id": "a", "label": "One"},
                {"id": "a", "label": "Two"},
            ],
            "edges": [{"from": "a", "to": "a"}],
        }
    )
    with pytest.raises(SchemaValidationError, match="duplicate node ids"):
        validate_lesson(bad_dup, SCHEMA_FILE)

    bad_edge = _sample_lesson(
        diagram={
            "title": "Bad Edge",
            "layout": "flow",
            "nodes": [
                {"id": "a", "label": "One"},
                {"id": "b", "label": "Two"},
            ],
            "edges": [{"from": "a", "to": "missing"}],
        }
    )
    with pytest.raises(SchemaValidationError, match="unknown node"):
        validate_lesson(bad_edge, SCHEMA_FILE)
