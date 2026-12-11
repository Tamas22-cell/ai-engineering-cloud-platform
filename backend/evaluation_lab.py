"""Dataset-aware, deterministic comparison of regression experiment runs.

Pure functions: no database writes or model deployments.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from typing import Mapping, Sequence


@dataclass(frozen=True)
class EvaluationRun:
    run_id: str
    dataset_version: str | None
    metrics: Mapping[str, float]


def compare_regression_runs(
    runs: Sequence[EvaluationRun],
    *,
    require_same_dataset: bool = True,
) -> dict:
    """Rank valid runs by MAE, then RMSE, then run ID.

    Cross-dataset rankings are rejected by default. Missing or nonfinite MAE
    excludes a run. RMSE and R2 are optional; invalid values become None.
    """
    eligible = []
    excluded = []
    for run in runs:
        mae = run.metrics.get("mae")
        if mae is None or not isfinite(float(mae)):
            excluded.append({"run_id": run.run_id, "reason": "missing_or_invalid_mae"})
            continue
        def optional_metric(name: str) -> float | None:
            value = run.metrics.get(name)
            return float(value) if value is not None and isfinite(float(value)) else None

        eligible.append({
            "run_id": run.run_id,
            "dataset_version": run.dataset_version,
            "mae": float(mae),
            "rmse": optional_metric("rmse"),
            "r2": optional_metric("r2"),
        })

    datasets = sorted({item["dataset_version"] for item in eligible if item["dataset_version"]})
    unknown_dataset = any(not item["dataset_version"] for item in eligible)
    comparable = len(datasets) == 1 and not unknown_dataset and bool(eligible)
    if require_same_dataset and not comparable:
        return {
            "comparable": False,
            "reason": "dataset_version_missing_or_mismatch",
            "dataset_versions": datasets,
            "ranking": [],
            "excluded": excluded,
        }
    ranking = sorted(
        eligible,
        key=lambda item: (item["mae"], item["rmse"] if item["rmse"] is not None else float("inf"), item["run_id"]),
    )
    return {
        "comparable": comparable,
        "reason": None if comparable else "cross_dataset_comparison_not_reliable",
        "dataset_versions": datasets,
        "ranking": [{"rank": index + 1, **item} for index, item in enumerate(ranking)],
        "excluded": excluded,
    }
