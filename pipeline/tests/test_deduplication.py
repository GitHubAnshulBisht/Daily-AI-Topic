from pathlib import Path

from pipeline.deduplicator import filter_unseen_concepts, find_duplicate_lesson
from pipeline.models import Concept
from pipeline.storage import save_lesson


def _sample_concept(cid: str = "react-agent-loop", name: str = "ReAct (Reason + Act) Agent Loop", aliases=None):
    return Concept(
        id=cid,
        track="agentic-ai",
        name=name,
        aliases=aliases or ["react pattern", "thought-action-observation"],
        level="foundational",
        prerequisites=[],
        source_urls=["https://arxiv.org/abs/2210.03629"],
    )


def _sample_lesson(lesson_id: str = "agentic-ai__react-agent-loop__2026-12-25", concept_id: str = "react-agent-loop", title: str = "ReAct Agent Loop"):
    return {
        "id": lesson_id,
        "concept_id": concept_id,
        "track": "agentic-ai",
        "type": "concept",
        "title": title,
        "what": "ReAct combines reasoning traces with tool actions in a loop.",
        "why": "It grounds reasoning in real observations.",
        "example": "SELECT * FROM runs;",
        "when_not_to_use": "Simple deterministic ETL.",
        "azure_aws_mapping": {"azure": "Azure AI Foundry", "aws": "Amazon Bedrock"},
        "deeper": "More details.",
        "quiz": [
            {"question": "Q1", "options": ["A", "B", "C"], "answer_index": 0, "explanation": "A"},
            {"question": "Q2", "options": ["A", "B", "C"], "answer_index": 1, "explanation": "B"},
            {"question": "Q3", "options": ["A", "B", "C"], "answer_index": 2, "explanation": "C"},
        ],
        "source_urls": ["https://arxiv.org/abs/2210.03629"],
        "published_on": "2026-12-25",
        "version": "1.0",
    }


def test_dedup_by_concept_id():
    existing = [_sample_lesson()]
    c = _sample_concept(cid="react-agent-loop")
    assert find_duplicate_lesson(c, existing) is not None


def test_dedup_by_alias():
    existing = [_sample_lesson(concept_id="other-id", title="React Pattern")]
    c = _sample_concept(cid="new-id", name="Something Else", aliases=["react pattern"])
    assert find_duplicate_lesson(c, existing) is not None


def test_dedup_by_title_and_summary_similarity():
    existing = [_sample_lesson(concept_id="other-id", title="ReAct Agent Loop")]
    c = _sample_concept(cid="brand-new-id", name="Unrelated Name", aliases=[])
    dup = find_duplicate_lesson(
        c,
        existing,
        candidate_title="ReAct Agent Loop",
        candidate_summary="ReAct combines reasoning traces with tool actions in a loop.",
        similarity_threshold=0.72,
    )
    assert dup is not None


def test_filter_unseen_concepts_excludes_covered():
    c1 = _sample_concept(cid="react-agent-loop")
    c2 = _sample_concept(cid="structured-outputs", name="Structured Outputs", aliases=["json mode"])
    existing = [_sample_lesson(concept_id="react-agent-loop")]
    unseen = filter_unseen_concepts([c1, c2], existing)
    assert [c.id for c in unseen] == ["structured-outputs"]


def test_save_lesson_is_idempotent_on_rerun(tmp_path: Path):
    lesson = _sample_lesson()
    first = save_lesson(lesson, tmp_path)
    assert first.exists()

    modified = dict(lesson, title="Should Not Overwrite")
    second = save_lesson(modified, tmp_path)
    assert second == first
    assert "ReAct Agent Loop" in first.read_text(encoding="utf-8")
