import argparse
import logging
from pathlib import Path
from typing import Any

from pipeline.checker import check_lesson
from pipeline.collector import collect_feeds, fetch_url_document, load_sources_config
from pipeline.config import load_config
from pipeline.deduplicator import filter_unseen_concepts, find_duplicate_lesson, load_existing_lessons
from pipeline.diagram_svg import save_diagram_svg
from pipeline.llm_client import GeminiClient
from pipeline.models import PipelineConfig, SourceDocument
from pipeline.selector import load_concepts, select_candidates
from pipeline.storage import export_lessons_markdown, save_lesson, write_track_index
from pipeline.validator import validate_lesson
from pipeline.writer import write_lesson

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("pipeline")


def run_pipeline(
    track: str,
    count: int,
    config: PipelineConfig,
    export_md_path: Path | None = None,
    llm: GeminiClient | None = None,
) -> list[dict[str, Any]]:
    """Run collect -> deduplicate -> select -> write -> check -> validate -> save."""
    sources_cfg = load_sources_config(config.paths.sources_file)
    allowed_domains = sources_cfg.get("allowed_domains", [])

    # 1. Collect feed items (best-effort; concept source_urls are our primary grounded sources)
    feed_items = collect_feeds(sources_cfg, track=track, timeout_seconds=config.pipeline.fetch_timeout_seconds)
    logger.info("Collected %d feed items for track=%s", len(feed_items), track)

    # 2. Load concepts and existing lessons, then deduplicate
    concepts_file = config.paths.concepts_dir / f"{track}.yaml"
    all_concepts = load_concepts(concepts_file)
    track_lessons_dir = config.paths.lessons_dir / track
    existing_lessons = load_existing_lessons(track_lessons_dir)
    completed_ids = {l["concept_id"] for l in existing_lessons}

    unseen = filter_unseen_concepts(
        all_concepts,
        existing_lessons,
        similarity_threshold=config.pipeline.similarity_threshold,
    )
    # 3. Select candidates in prerequisite order (buffer extra in case any fail/skip)
    candidates = select_candidates(unseen, completed_ids, count=max(count * 2, count))
    logger.info("Selected %d candidate concepts (target=%d)", len(candidates), count)

    client = llm or GeminiClient(config)
    generated: list[dict[str, Any]] = []

    for concept in candidates:
        if len(generated) >= count:
            break
        try:
            # Fetch official source pages for this concept
            docs: list[SourceDocument] = []
            for url in concept.source_urls:
                try:
                    docs.append(
                        fetch_url_document(
                            url,
                            allowed_domains=allowed_domains,
                            timeout_seconds=config.pipeline.fetch_timeout_seconds,
                            max_chars=config.pipeline.max_source_chars,
                        )
                    )
                except Exception as fetch_exc:
                    logger.warning("Failed to fetch %s for %s: %s", url, concept.id, fetch_exc)

            if not docs:
                logger.warning("Skipping %s: no source documents loaded", concept.id)
                continue

            # 4. Write lesson (with backoff + fallback)
            draft, writer_model = write_lesson(concept, docs, config=config, llm=client)

            # Re-check deduplication against generated title/summary
            if find_duplicate_lesson(
                concept,
                existing_lessons + generated,
                candidate_title=draft.get("title"),
                candidate_summary=draft.get("what"),
                similarity_threshold=config.pipeline.similarity_threshold,
            ):
                logger.info("Skipping %s: duplicate detected after draft", concept.id)
                continue

            # 5. Fact-check against source text
            check = check_lesson(draft, docs, config=config, llm=client)
            if check.status == "skip" or check.lesson is None:
                logger.warning("Checker skipped %s: %s", concept.id, check.reason)
                continue

            final_lesson = check.lesson

            # 6. Render diagram SVG (if present) and validate against shared JSON Schema
            if config.paths.diagrams_dir is not None and isinstance(final_lesson.get("diagram"), dict):
                rel_svg = save_diagram_svg(final_lesson, config.paths.diagrams_dir)
                if rel_svg:
                    final_lesson["diagram_path"] = rel_svg
            validate_lesson(final_lesson, config.paths.schema_file, allowed_domains=allowed_domains)

            # 7. Save atomically
            saved_path = save_lesson(final_lesson, config.paths.lessons_dir)
            generated.append(final_lesson)
            logger.info(
                "Saved %s (%s, writer=%s, check=%s) -> %s",
                final_lesson["id"],
                concept.id,
                writer_model,
                check.status,
                saved_path.name,
            )
        except Exception as exc:
            # Fault isolation: one failed lesson must not stop the run.
            logger.error("Failed lesson for concept %s: %s", concept.id, exc)
            continue

    write_track_index(config.paths.lessons_dir, track)

    if export_md_path is not None:
        all_saved = load_existing_lessons(track_lessons_dir)
        export_lessons_markdown(all_saved, export_md_path, track=track)
        logger.info("Exported %d lessons to %s", len(all_saved), export_md_path)

    return generated


def main() -> None:
    parser = argparse.ArgumentParser(description="Daily AI Topic lesson pipeline")
    parser.add_argument("--track", default="agentic-ai", help="Track name (e.g. agentic-ai)")
    parser.add_argument("--count", type=int, default=14, help="Number of lessons to generate")
    parser.add_argument("--export-md", type=str, default=None, help="Optional Markdown export path")
    parser.add_argument("--config", type=str, default=None, help="Optional path to config.yaml")
    args = parser.parse_args()

    cfg = load_config(Path(args.config) if args.config else None)
    export_path = Path(args.export_md) if args.export_md else (cfg.paths.exports_dir / f"{args.track}-lessons.md")
    run_pipeline(track=args.track, count=args.count, config=cfg, export_md_path=export_path)


if __name__ == "__main__":
    main()
