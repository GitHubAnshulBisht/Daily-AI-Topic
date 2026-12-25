import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def update_feed_health(
    health_file: Path,
    feed_results: dict[str, int],
    now: datetime | None = None,
    stale_days: int = 7,
) -> list[str]:
    """Update per-feed health state and return feed IDs empty/failing for >= stale_days."""
    current = now or datetime.now(timezone.utc)
    if health_file.exists():
        state: dict[str, Any] = json.loads(health_file.read_text(encoding="utf-8"))
    else:
        state = {"feeds": {}}

    feeds_state: dict[str, Any] = state.setdefault("feeds", {})
    stale_feeds: list[str] = []

    for feed_id, count in feed_results.items():
        entry = feeds_state.get(feed_id, {})
        if count > 0:
            entry["last_non_empty_at"] = current.isoformat()
            entry["empty_since"] = None
            entry["last_count"] = count
        else:
            if not entry.get("empty_since"):
                entry["empty_since"] = entry.get("last_non_empty_at") or current.isoformat()
            entry["last_count"] = 0

        entry["last_checked_at"] = current.isoformat()
        feeds_state[feed_id] = entry

        empty_since_raw = entry.get("empty_since")
        if empty_since_raw:
            empty_since = datetime.fromisoformat(empty_since_raw)
            if empty_since.tzinfo is None:
                empty_since = empty_since.replace(tzinfo=timezone.utc)
            if (current - empty_since).days >= stale_days:
                stale_feeds.append(feed_id)

    state["updated_at"] = current.isoformat()
    state["stale_feeds"] = stale_feeds
    health_file.parent.mkdir(parents=True, exist_ok=True)
    health_file.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return stale_feeds
