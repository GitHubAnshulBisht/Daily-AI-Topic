import argparse
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pipeline.checker import check_lesson
from pipeline.cli import run_pipeline
from pipeline.collector import collect_feeds, fetch_url_document, load_sources_config
from pipeline.config import load_config
from pipeline.deduplicator import find_duplicate_lesson, load_existing_lessons
from pipeline.diagram_svg import save_diagram_svg
from pipeline.feed_health import update_feed_health
from pipeline.llm_client import GeminiClient
from pipeline.models import Concept, FeedItem, PipelineConfig
from pipeline.publish import build_static_site
from pipeline.selector import load_concepts
from pipeline.storage import save_lesson, write_track_index
from pipeline.validator import validate_lesson
from pipeline.writer import write_lesson

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("nightly")


def resolve_mode(requested_mode: str, now: datetime | None = None, news_weekdays: tuple[int, ...] = (1, 4)) -> str:
    """Resolve 'auto' to 'news' on 2 days/week and 'concept' on 5 days/week."""
    if requested_mode in ("concept", "news"):
        return requested_mode
    dt = now or datetime.now(timezone.utc)
    return "news" if dt.weekday() in news_weekdays else "concept"


def _try_news_or_update_for_track(
    track: str,
    feed_items: list[FeedItem],
    allowed_domains: list[str],
    config: PipelineConfig,
    llm: GeminiClient,
) -> dict[str, Any] | None:
    """Try generating 1 news or update lesson from collected feeds for `track`."""
    track_lessons_dir = config.paths.lessons_dir / track
    existing = load_existing_lessons(track_lessons_dir)
    concepts = load_concepts(config.paths.concepts_dir / f"{track}.yaml")

    for item in feed_items:
        if not item.url or not item.title:
            continue
        # Check if this feed item is already covered
        pseudo_concept = Concept(
            id=f"news-{abs(hash(item.url)) % 100000}",
            track=track,
            name=item.title,
            aliases=[],
            level="intermediate",
            prerequisites=[],
            source_urls=[item.url],
        )
        dup = find_duplicate_lesson(
            pseudo_concept,
            existing,
            candidate_title=item.title,
            candidate_summary=item.summary,
            similarity_threshold=config.pipeline.similarity_threshold,
        )

        lesson_type = "news"
        updates_id = None
        if dup is not None:
            # If it's the exact same URL/title, skip; otherwise treat as an update to the original concept
            if item.url in dup.get("source_urls", []):
                continue
            lesson_type = "update"
            updates_id = dup["id"]
            pseudo_concept = Concept(
                id=dup["concept_id"],
                track=track,
                name=item.title,
                aliases=[],
                level="intermediate",
                prerequisites=[],
                source_urls=[item.url],
            )
        else:
            # Also match against known concepts if it's an update to an already-published concept
            for c in concepts:
                if c.name.lower() in item.title.lower():
                    covered = next((l for l in existing if l["concept_id"] == c.id), None)
                    if covered is not None:
                        lesson_type = "update"
                        updates_id = covered["id"]
                        pseudo_concept = Concept(
                            id=c.id,
                            track=track,
                            name=item.title,
                            aliases=c.aliases,
                            level=c.level,
                            prerequisites=c.prerequisites,
                            source_urls=[item.url],
                        )
                    break

        try:
            doc = fetch_url_document(
                item.url,
                allowed_domains=allowed_domains,
                timeout_seconds=config.pipeline.fetch_timeout_seconds,
                max_chars=config.pipeline.max_source_chars,
            )
            draft, _ = write_lesson(
                pseudo_concept,
                [doc],
                config=config,
                llm=llm,
                lesson_type=lesson_type,
                updates_lesson_id=updates_id,
            )
            check = check_lesson(draft, [doc], config=config, llm=llm)
            if check.status == "skip" or check.lesson is None:
                continue
            if config.paths.diagrams_dir is not None and isinstance(check.lesson.get("diagram"), dict):
                rel_svg = save_diagram_svg(check.lesson, config.paths.diagrams_dir)
                if rel_svg:
                    check.lesson["diagram_path"] = rel_svg
            validate_lesson(check.lesson, config.paths.schema_file, allowed_domains=allowed_domains)
            save_lesson(check.lesson, config.paths.lessons_dir)
            write_track_index(config.paths.lessons_dir, track)
            return check.lesson
        except Exception as exc:
            logger.warning("News candidate failed for %s (%s): %s", track, item.url, exc)
            continue

    return None


def run_nightly(
    config: PipelineConfig,
    mode: str = "auto",
    tracks: list[str] | None = None,
    llm: GeminiClient | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Run nightly generation: at most 1 lesson per track, 2d news/update + 5d concepts."""
    effective_mode = resolve_mode(mode, now=now, news_weekdays=config.pipeline.news_weekdays_utc)
    target_tracks = tracks or list(config.pipeline.tracks)
    max_per_track = config.pipeline.nightly_max_per_track
    sources_cfg = load_sources_config(config.paths.sources_file)
    allowed_domains = sources_cfg.get("allowed_domains", [])

    # Check feed health across all feeds
    feed_counts: dict[str, int] = {}
    items_by_track: dict[str, list[FeedItem]] = {t: [] for t in target_tracks}
    for feed in sources_cfg.get("feeds", []):
        fid = feed["id"]
        matched = [t for t in target_tracks if t in feed.get("tracks", [])]
        if not matched:
            continue
        single_cfg = {"allowed_domains": allowed_domains, "feeds": [feed]}
        collected = collect_feeds(single_cfg, track=matched[0], timeout_seconds=config.pipeline.fetch_timeout_seconds)
        feed_counts[fid] = len(collected)
        for t in matched:
            items_by_track[t].extend(collected)

    stale_feeds: list[str] = []
    if config.paths.feed_health_file is not None:
        stale_feeds = update_feed_health(
            config.paths.feed_health_file,
            feed_counts,
            now=now,
            stale_days=config.pipeline.feed_stale_days,
        )
        if stale_feeds:
            logger.warning("Feeds empty/failing for >=%d days: %s", config.pipeline.feed_stale_days, stale_feeds)

    client = llm or GeminiClient(config)
    generated_by_track: dict[str, list[dict[str, Any]]] = {}

    for track in target_tracks:
        if max_per_track <= 0:
            generated_by_track[track] = []
            continue
        if effective_mode == "news":
            news_lesson = _try_news_or_update_for_track(
                track,
                items_by_track.get(track, []),
                allowed_domains,
                config,
                client,
            )
            if news_lesson is not None:
                generated_by_track[track] = [news_lesson]
                continue
            # Fallback to 1 concept lesson if no novel news/update passed
        generated_by_track[track] = run_pipeline(
            track=track,
            count=max_per_track,
            config=config,
            export_md_path=None,
            llm=client,
        )

    build_static_site()
    return {
        "mode": effective_mode,
        "generated": {t: [l["id"] for l in ls] for t, ls in generated_by_track.items()},
        "stale_feeds": stale_feeds,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Nightly multi-track AI lesson runner")
    parser.add_argument("--mode", choices=["auto", "concept", "news"], default="auto")
    parser.add_argument("--tracks", nargs="*", default=None)
    parser.add_argument("--config", default=None)
    args = parser.parse_args()

    cfg = load_config(Path(args.config) if args.config else None)
    summary = run_nightly(cfg, mode=args.mode, tracks=args.tracks)
    logger.info("Nightly summary: %s", summary)
    if summary["stale_feeds"]:
        # Exit 2 so GitHub Actions can detect stale feeds and open an issue.
        raise SystemExit(2)


if __name__ == "__main__":
    main()
