from pathlib import Path
import yaml

from pipeline.models import Concept


def load_concepts(concepts_file: Path) -> list[Concept]:
    """Load concepts from /content/concepts/<track>.yaml preserving prerequisite order."""
    raw = yaml.safe_load(concepts_file.read_text(encoding="utf-8"))
    return [
        Concept(
            id=item["id"],
            track=item["track"],
            name=item["name"],
            aliases=list(item.get("aliases", [])),
            level=item.get("level", "intermediate"),
            prerequisites=list(item.get("prerequisites", [])),
            source_urls=list(item.get("source_urls", [])),
        )
        for item in raw.get("concepts", [])
    ]


def select_candidates(
    unseen_concepts: list[Concept],
    completed_concept_ids: set[str],
    count: int,
) -> list[Concept]:
    """Select up to `count` unseen concepts in prerequisite order.

    A concept is eligible if all its prerequisites are already completed OR
    included earlier in the selected batch.
    """
    selected: list[Concept] = []
    available = set(completed_concept_ids)

    for concept in unseen_concepts:
        if len(selected) >= count:
            break
        if all(prereq in available for prereq in concept.prerequisites):
            selected.append(concept)
            available.add(concept.id)

    # If strict prerequisite gating yields fewer than count (e.g. a prior concept failed),
    # fill remaining slots in curriculum order so a single failed lesson never stalls progress.
    if len(selected) < count:
        selected_ids = {c.id for c in selected}
        for concept in unseen_concepts:
            if len(selected) >= count:
                break
            if concept.id not in selected_ids:
                selected.append(concept)
                selected_ids.add(concept.id)

    return selected
