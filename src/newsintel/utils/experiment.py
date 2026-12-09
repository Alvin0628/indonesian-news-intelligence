import json
import re
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import yaml

from newsintel.config import Settings
from newsintel.utils.runtime import runtime_metadata


def create_run(name: str, settings: Settings, root: Path, dataset_version: str | None = None) -> tuple[Path, Path]:
    if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
        raise ValueError("Invalid run name")
    run_id = f"{name}_{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}_{uuid4().hex[:8]}"
    run = settings.paths.runs / run_id
    artifact = settings.paths.artifacts / run_id
    run.mkdir(parents=True, exist_ok=False)
    artifact.mkdir(parents=True, exist_ok=False)
    (run / "plots").mkdir()
    (run / "config.yaml").write_text(yaml.safe_dump(settings.model_dump(mode="json")), encoding="utf-8")
    metadata = {"run_id": run_id, "created_at": datetime.now(timezone.utc).isoformat(),
                "dataset_version": dataset_version, "artifact_dir": str(artifact),
                "runtime": runtime_metadata(root)}
    (run / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return run, artifact


def save_metrics(run: Path, metrics: dict) -> None:
    (run / "metrics.json").write_text(json.dumps(metrics, indent=2, allow_nan=False), encoding="utf-8")
