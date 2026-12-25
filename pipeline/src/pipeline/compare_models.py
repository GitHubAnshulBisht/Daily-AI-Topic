import argparse
import logging
import time
from dataclasses import dataclass, replace
from pathlib import Path

from pipeline.checker import check_lesson
from pipeline.collector import fetch_url_document, load_sources_config
from pipeline.config import load_config
from pipeline.llm_client import GeminiClient
from pipeline.models import PipelineConfig, SourceDocument
from pipeline.selector import load_concepts
from pipeline.validator import validate_lesson
from pipeline.writer import write_lesson

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("compare_models")


@dataclass
class SampleRunResult:
    concept_id: str
    model: str
    used_model: str
    schema_ok: bool
    checker_status: str
    latency_seconds: float
    word_count: int
    error: str = ""


def _count_lesson_words(lesson: dict) -> int:
    parts = [
        str(lesson.get("title", "")),
        str(lesson.get("what", "")),
        str(lesson.get("why", "")),
        str(lesson.get("example", "")),
        str(lesson.get("when_not_to_use", "")),
        str(lesson.get("deeper", "")),
    ]
    return sum(len(p.split()) for p in parts)


def run_model_comparison(
    config: PipelineConfig,
    baseline_model: str,
    candidate_model: str,
    track: str = "agentic-ai",
    samples: int = 20,
    output_path: Path | None = None,
    llm: GeminiClient | None = None,
) -> dict[str, list[SampleRunResult]]:
    """Run up to `samples` concepts through both baseline and candidate models and write a Markdown report."""
    sources_cfg = load_sources_config(config.paths.sources_file)
    allowed_domains = sources_cfg.get("allowed_domains", [])
    concepts = load_concepts(config.paths.concepts_dir / f"{track}.yaml")[:samples]
    client = llm or GeminiClient(config)

    results: dict[str, list[SampleRunResult]] = {
        baseline_model: [],
        candidate_model: [],
    }

    # Fetch each concept's source once so both models see the exact same input text.
    concept_sources: list[tuple[object, list[SourceDocument]]] = []
    for concept in concepts:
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
            except Exception as exc:
                logger.warning("Skipping URL %s for %s: %s", url, concept.id, exc)
        if docs:
            concept_sources.append((concept, docs))

    for model_name in (baseline_model, candidate_model):
        model_cfg = replace(
            config,
            models=replace(config.models, writer=model_name),
        )
        for concept, docs in concept_sources:
            start = time.monotonic()
            try:
                draft, used_model = write_lesson(concept, docs, config=model_cfg, llm=client)
                latency = time.monotonic() - start
                schema_ok = True
                err_msg = ""
                check = check_lesson(draft, docs, config=model_cfg, llm=client)
                candidate_lesson = check.lesson if check.lesson is not None else draft
                try:
                    validate_lesson(candidate_lesson, config.paths.schema_file, allowed_domains=allowed_domains)
                except Exception as val_exc:
                    schema_ok = False
                    err_msg = str(val_exc)
                results[model_name].append(
                    SampleRunResult(
                        concept_id=concept.id,
                        model=model_name,
                        used_model=used_model,
                        schema_ok=schema_ok,
                        checker_status=check.status,
                        latency_seconds=round(latency, 2),
                        word_count=_count_lesson_words(candidate_lesson),
                        error=err_msg,
                    )
                )
            except Exception as exc:
                latency = time.monotonic() - start
                results[model_name].append(
                    SampleRunResult(
                        concept_id=concept.id,
                        model=model_name,
                        used_model="",
                        schema_ok=False,
                        checker_status="error",
                        latency_seconds=round(latency, 2),
                        word_count=0,
                        error=str(exc),
                    )
                )

    report_path = output_path or (config.paths.exports_dir / "model-comparison.md")
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(format_comparison_markdown(results, track, len(concept_sources)), encoding="utf-8")
    logger.info("Wrote model comparison report to %s", report_path)
    return results


def format_comparison_markdown(
    results: dict[str, list[SampleRunResult]],
    track: str,
    sample_count: int,
) -> str:
    lines = [
        f"# Model Comparison Report ({track}, {sample_count} samples)",
        "",
        "| Model | Schema Pass | Checker Pass | Revised | Skip/Error | Avg Latency (s) | Avg Words | Fallbacks |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for model_name, rows in results.items():
        n = max(len(rows), 1)
        schema_pass = sum(1 for r in rows if r.schema_ok)
        chk_pass = sum(1 for r in rows if r.checker_status == "pass")
        chk_rev = sum(1 for r in rows if r.checker_status == "revised")
        chk_skip = sum(1 for r in rows if r.checker_status in ("skip", "error"))
        avg_lat = sum(r.latency_seconds for r in rows) / n
        avg_words = sum(r.word_count for r in rows) / n
        fallbacks = sum(1 for r in rows if r.used_model and r.used_model != model_name)
        lines.append(
            f"| `{model_name}` | {schema_pass}/{len(rows)} | {chk_pass} | {chk_rev} | {chk_skip} | {avg_lat:.2f} | {avg_words:.0f} | {fallbacks} |"
        )

    lines.extend(["", "## Per-Concept Details", ""])
    lines.append("| Concept | Model | Schema | Checker | Latency (s) | Words | Notes |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for model_name, rows in results.items():
        for r in rows:
            note = r.error[:60] if r.error else (f"fallback->{r.used_model}" if r.used_model != model_name and r.used_model else "")
            lines.append(
                f"| `{r.concept_id}` | `{model_name}` | {'OK' if r.schema_ok else 'FAIL'} | {r.checker_status} | {r.latency_seconds:.2f} | {r.word_count} | {note} |"
            )
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare a candidate Gemini model against baseline on sample lessons")
    parser.add_argument("--candidate-model", required=True, help="New model ID to evaluate")
    parser.add_argument("--baseline-model", default=None, help="Baseline model ID (defaults to config writer model)")
    parser.add_argument("--track", default="agentic-ai", help="Track to sample concepts from")
    parser.add_argument("--samples", type=int, default=20, help="Number of sample concepts to compare")
    parser.add_argument("--output", default=None, help="Output Markdown report path")
    parser.add_argument("--config", default=None, help="Optional path to config.yaml")
    args = parser.parse_args()

    cfg = load_config(Path(args.config) if args.config else None)
    baseline = args.baseline_model or cfg.models.writer
    output = Path(args.output) if args.output else None
    run_model_comparison(
        config=cfg,
        baseline_model=baseline,
        candidate_model=args.candidate_model,
        track=args.track,
        samples=args.samples,
        output_path=output,
    )


if __name__ == "__main__":
    main()
