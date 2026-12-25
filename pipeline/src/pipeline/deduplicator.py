import json
import re
from pathlib import Path
from typing import Any

from pipeline.models import Concept

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def normalize_text(value: str) -> str:
    """Lowercase and collapse whitespace/punctuation for stable comparisons."""
    return " ".join(_TOKEN_RE.findall(value.lower()))


def token_jaccard(a: str, b: str) -> float:
    """Compute Jaccard similarity between normalized token sets."""
    tokens_a = set(_TOKEN_RE.findall(a.lower()))
    tokens_b = set(_TOKEN_RE.findall(b.lower()))
    if not tokens_a or not tokens_b:
        return 0.0
    return len(tokens_a & tokens_b) / len(tokens_a | tokens_b)


def load_existing_lessons(lessons_track_dir: Path) -> list[dict[str, Any]]:
    """Load all published lesson JSON files for a track."""
    if not lessons_track_dir.exists():
        return []
    lessons: list[dict[str, Any]] = []
    for path in sorted(lessons_track_dir.glob("*.json")):
        if path.name == "index.json":
            continue
        lessons.append(json.loads(path.read_text(encoding="utf-8")))
    return lessons


def find_duplicate_lesson(
    concept: Concept,
    existing_lessons: list[dict[str, Any]],
    candidate_title: str | None = None,
    candidate_summary: str | None = None,
    similarity_threshold: float = 0.72,
) -> dict[str, Any] | None:
    """Return the matching existing lesson if concept_id, aliases, or title/summary already exist."""
    candidate_keys = {normalize_text(concept.id), normalize_text(concept.name)}
    candidate_keys.update(normalize_text(alias) for alias in concept.aliases)
    if candidate_title:
        candidate_keys.add(normalize_text(candidate_title))
    candidate_keys.discard("")

    for lesson in existing_lessons:
        if lesson.get("concept_id") == concept.id:
            return lesson

        past_title_norm = normalize_text(lesson.get("title", ""))
        past_cid_norm = normalize_text(lesson.get("concept_id", ""))
        if past_title_norm in candidate_keys or past_cid_norm in candidate_keys:
            return lesson

        if candidate_title and token_jaccard(candidate_title, lesson.get("title", "")) >= similarity_threshold:
            return lesson

        if candidate_summary and token_jaccard(candidate_summary, lesson.get("what", "")) >= similarity_threshold:
            return lesson

    return None


def filter_unseen_concepts(
    concepts: list[Concept],
    existing_lessons: list[dict[str, Any]],
    similarity_threshold: float = 0.72,
) -> list[Concept]:
    """Return concepts that have not already been covered by existing lessons."""
    return [
        c
        for c in concepts
        if find_duplicate_lesson(
            c,
            existing_lessons,
            similarity_threshold=similarity_threshold,
        )
        is None
    ]
