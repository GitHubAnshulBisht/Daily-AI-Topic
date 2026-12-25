import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def save_lesson(lesson: dict[str, Any], lessons_dir: Path) -> Path:
    """Atomically save a validated lesson JSON to /content/lessons/<track>/<id>.json."""
    track_dir = lessons_dir / lesson["track"]
    track_dir.mkdir(parents=True, exist_ok=True)
    target = track_dir / f"{lesson['id']}.json"

    # Idempotency: do not overwrite an existing non-update lesson.
    if target.exists():
        return target

    tmp = track_dir / f".{lesson['id']}.json.tmp"
    tmp.write_text(json.dumps(lesson, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(target)
    return target


def write_track_index(lessons_dir: Path, track: str) -> Path:
    """Write index.json summarizing all published lessons for a track."""
    track_dir = lessons_dir / track
    track_dir.mkdir(parents=True, exist_ok=True)
    entries: list[dict[str, Any]] = []
    for path in sorted(track_dir.glob("*.json")):
        if path.name == "index.json":
            continue
        lesson = json.loads(path.read_text(encoding="utf-8"))
        entries.append(
            {
                "id": lesson["id"],
                "concept_id": lesson["concept_id"],
                "track": lesson["track"],
                "type": lesson["type"],
                "title": lesson["title"],
                "published_on": lesson["published_on"],
                "path": f"lessons/{track}/{path.name}",
            }
        )

    index_payload = {
        "version": "1.0",
        "track": track,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "count": len(entries),
        "lessons": entries,
    }
    index_path = track_dir / "index.json"
    index_path.write_text(json.dumps(index_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return index_path


def export_lessons_markdown(lessons: list[dict[str, Any]], output_path: Path, track: str) -> Path:
    """Export lessons as one readable Markdown file."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = [
        f"# Daily AI Topic — {track} ({len(lessons)} lessons)",
        "",
    ]

    for idx, lesson in enumerate(lessons, 1):
        lines.extend(
            [
                f"## {idx}. {lesson['title']}",
                f"- **Concept ID:** `{lesson['concept_id']}` | **Type:** `{lesson['type']}` | **Published:** {lesson['published_on']}",
                "",
                "### What it is",
                lesson["what"],
                "",
                "### Why it matters",
                lesson["why"],
                "",
                "### Example",
                lesson["example"],
                "",
                "### When not to use",
                lesson["when_not_to_use"],
                "",
                "### Azure & AWS Mapping",
                f"- **Azure:** {lesson['azure_aws_mapping']['azure']}",
                f"- **AWS:** {lesson['azure_aws_mapping']['aws']}",
                "",
                "### Go Deeper",
                lesson["deeper"],
                "",
                "### Quiz",
            ]
        )
        for q_idx, q in enumerate(lesson["quiz"], 1):
            lines.append(f"{q_idx}. **{q['question']}**")
            for opt_idx, opt in enumerate(q["options"]):
                marker = " (correct)" if opt_idx == q["answer_index"] else ""
                lines.append(f"   - {opt}{marker}")
            lines.append(f"   - *Explanation:* {q['explanation']}")
        lines.append("")
        lines.append("### Sources")
        for url in lesson["source_urls"]:
            lines.append(f"- {url}")
        lines.extend(["", "---", ""])

    output_path.write_text("\n".join(lines), encoding="utf-8")
    return output_path
