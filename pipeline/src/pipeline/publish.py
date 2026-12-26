import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pipeline.config import load_config
from pipeline.selector import load_concepts


def build_static_site(output_dir: Path | None = None) -> Path:
    """Build static JSON site (index.json + lessons/<track>/*.json) for GitHub Pages."""
    cfg = load_config()
    repo_root = cfg.paths.schema_file.parents[1]
    site_dir = (output_dir or (repo_root / "docs")).resolve()
    site_dir.mkdir(parents=True, exist_ok=True)

    tracks: list[str] = []
    concepts_index: list[dict[str, Any]] = []
    lessons_index: list[dict[str, Any]] = []

    for concept_file in sorted(cfg.paths.concepts_dir.glob("*.yaml")):
        track = concept_file.stem
        tracks.append(track)
        concepts = load_concepts(concept_file)
        for order, c in enumerate(concepts):
            concepts_index.append(
                {
                    "id": c.id,
                    "track": c.track,
                    "name": c.name,
                    "prerequisites": c.prerequisites,
                    "order": order,
                }
            )

        track_src = cfg.paths.lessons_dir / track
        if not track_src.exists():
            continue
        track_dst = site_dir / "lessons" / track
        track_dst.mkdir(parents=True, exist_ok=True)

        for lesson_file in sorted(track_src.glob("*.json")):
            if lesson_file.name == "index.json":
                continue
            lesson = json.loads(lesson_file.read_text(encoding="utf-8"))
            shutil.copy2(lesson_file, track_dst / lesson_file.name)
            diagram_rel = lesson.get("diagram_path")
            if diagram_rel and cfg.paths.diagrams_dir is not None:
                src_svg = cfg.paths.lessons_dir.parent / diagram_rel
                if src_svg.exists():
                    dst_svg = site_dir / diagram_rel
                    dst_svg.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src_svg, dst_svg)
            entry: dict[str, Any] = {
                "id": lesson["id"],
                "concept_id": lesson["concept_id"],
                "track": lesson["track"],
                "type": lesson["type"],
                "title": lesson["title"],
                "published_on": lesson["published_on"],
                "path": f"lessons/{track}/{lesson_file.name}",
            }
            if diagram_rel:
                entry["diagram_path"] = diagram_rel
            lessons_index.append(entry)

    root_index = {
        "version": cfg.pipeline.lesson_version,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "tracks": tracks,
        "concepts": concepts_index,
        "lessons": lessons_index,
    }
    (site_dir / "index.json").write_text(
        json.dumps(root_index, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return site_dir


if __name__ == "__main__":
    out = build_static_site()
    print(f"Built static Pages site at {out}")
