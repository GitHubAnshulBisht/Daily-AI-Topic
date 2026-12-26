import json
from pathlib import Path
from typing import Any
from jsonschema import Draft202012Validator, FormatChecker

from pipeline.collector import is_allowed_url


class SchemaValidationError(ValueError):
    """Raised when a lesson fails JSON Schema or domain validation."""


def load_schema(schema_file: Path) -> dict[str, Any]:
    return json.loads(schema_file.read_text(encoding="utf-8"))


def validate_lesson(
    lesson: dict[str, Any],
    schema_file: Path,
    allowed_domains: list[str] | set[str] | None = None,
) -> None:
    """Validate a lesson dict against the shared JSON Schema and semantic rules."""
    schema = load_schema(schema_file)
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    errors = sorted(validator.iter_errors(lesson), key=lambda e: list(e.path))
    if errors:
        messages = [f"{'.'.join(str(p) for p in err.path) or '<root>'}: {err.message}" for err in errors]
        raise SchemaValidationError("Lesson failed schema validation: " + "; ".join(messages))

    for idx, q in enumerate(lesson["quiz"]):
        if q["answer_index"] >= len(q["options"]):
            raise SchemaValidationError(
                f"quiz[{idx}].answer_index ({q['answer_index']}) out of range for {len(q['options'])} options"
            )

    diagram = lesson.get("diagram")
    if isinstance(diagram, dict):
        node_ids = [n["id"] for n in diagram.get("nodes", [])]
        if len(node_ids) != len(set(node_ids)):
            raise SchemaValidationError("diagram.nodes contains duplicate node ids")
        node_id_set = set(node_ids)
        for idx, edge in enumerate(diagram.get("edges", [])):
            if edge["from"] not in node_id_set:
                raise SchemaValidationError(f"diagram.edges[{idx}].from references unknown node '{edge['from']}'")
            if edge["to"] not in node_id_set:
                raise SchemaValidationError(f"diagram.edges[{idx}].to references unknown node '{edge['to']}'")

    if allowed_domains is not None:
        for url in lesson["source_urls"]:
            if not is_allowed_url(url, allowed_domains):
                raise SchemaValidationError(f"source_url domain not allowed: {url}")
