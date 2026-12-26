import os
from pathlib import Path
import yaml
from dotenv import load_dotenv

from pipeline.models import (
    ModelConfig,
    PathsConfig,
    PipelineConfig,
    PipelineSettings,
    RateLimitConfig,
)


def load_config(config_path: Path | None = None, env_path: Path | None = None) -> PipelineConfig:
    """Load pipeline YAML config and environment variables without hard-coding model names or limits."""
    pipeline_root = Path(__file__).resolve().parents[2]
    cfg_file = (config_path or (pipeline_root / "config.yaml")).resolve()
    repo_root = pipeline_root.parent

    if env_path is not None:
        load_dotenv(dotenv_path=env_path, override=False)
    else:
        load_dotenv(dotenv_path=repo_root / ".env", override=False)

    raw = yaml.safe_load(cfg_file.read_text(encoding="utf-8"))
    cfg_dir = cfg_file.parent

    paths_raw = raw["paths"]
    paths = PathsConfig(
        concepts_dir=(cfg_dir / paths_raw["concepts_dir"]).resolve(),
        sources_file=(cfg_dir / paths_raw["sources_file"]).resolve(),
        lessons_dir=(cfg_dir / paths_raw["lessons_dir"]).resolve(),
        exports_dir=(cfg_dir / paths_raw["exports_dir"]).resolve(),
        schema_file=(cfg_dir / paths_raw["schema_file"]).resolve(),
        feed_health_file=(
            (cfg_dir / paths_raw["feed_health_file"]).resolve()
            if paths_raw.get("feed_health_file")
            else None
        ),
        diagrams_dir=(
            (cfg_dir / paths_raw["diagrams_dir"]).resolve()
            if paths_raw.get("diagrams_dir")
            else (cfg_dir / paths_raw["lessons_dir"]).resolve().parent / "diagrams"
        ),
    )

    models = ModelConfig(**raw["models"])
    rate_limits = RateLimitConfig(**raw["rate_limits"])
    pl_raw = dict(raw["pipeline"])
    if "tracks" in pl_raw:
        pl_raw["tracks"] = tuple(pl_raw["tracks"])
    if "news_weekdays_utc" in pl_raw:
        pl_raw["news_weekdays_utc"] = tuple(pl_raw["news_weekdays_utc"])
    pipeline = PipelineSettings(**pl_raw)
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()

    return PipelineConfig(
        models=models,
        rate_limits=rate_limits,
        pipeline=pipeline,
        paths=paths,
        gemini_api_key=api_key,
    )
