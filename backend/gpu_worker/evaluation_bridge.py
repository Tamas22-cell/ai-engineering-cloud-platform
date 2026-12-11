"""Offline Evaluation Lab report for PEFT adapters.

Training loss is recorded for provenance but never treated as evaluation.
This module does not claim model quality without held-out evaluation metrics.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Mapping

from gpu_worker.adapter_registry import verify_adapter


def build_adapter_evaluation(
    adapter_dir: Path,
    *,
    evaluation_dataset_id: str,
    metrics: Mapping[str, float],
    evaluator_id: str,
) -> dict:
    """Create a reproducible local evaluation record from externally computed metrics.

    The caller must compute held-out metrics independently; this function
    validates and records them, not runs inference or scoring.
    """
    adapter_dir = adapter_dir.resolve(strict=True)
    if not verify_adapter(adapter_dir):
        raise ValueError("Adapter integrity verification failed")
    if not evaluation_dataset_id.strip() or not evaluator_id.strip():
        raise ValueError("evaluation_dataset_id and evaluator_id are required")
    if not metrics:
        raise ValueError("At least one held-out metric is required")
    clean = {}
    for key, value in metrics.items():
        if not isinstance(key, str) or not key.strip():
            raise ValueError("Metric names must be nonempty strings")
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError(f"Invalid metric: {key}")
        clean[key] = float(value)
    manifest_path = adapter_dir / "adapter_manifest.json"
    manifest_bytes = manifest_path.read_bytes()
    manifest = json.loads(manifest_bytes)
    training_metadata = json.loads((adapter_dir / "training_metadata.json").read_text(encoding="utf-8"))
    report = {
        "schema_version": 1,
        "type": "adapter_evaluation_record",
        "adapter_manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
        "base_model_id": manifest["model_id"],
        "training_dataset_id": manifest["dataset_id"],
        "evaluation_dataset_id": evaluation_dataset_id,
        "method": manifest["method"],
        "evaluator_id": evaluator_id,
        "metrics": dict(sorted(clean.items())),
        "training_loss_not_evaluation": training_metadata.get("train_loss"),
        "evaluation_performed_by_this_module": False,
    }
    canonical = json.dumps(report, sort_keys=True, separators=(",", ":"), allow_nan=False)
    report["report_sha256"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return report


def save_adapter_evaluation(adapter_dir: Path, report: dict) -> Path:
    """Save an immutable local report. Does not publish to the production API."""
    output = adapter_dir / f"evaluation-{report['report_sha256']}.json"
    with output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
    return output
