"""Bounded, reproducible synthetic regression training for MLOps experiments."""
from datetime import datetime, timedelta, timezone
import os
import re
import hashlib
import json
import math
import structlog
from time import perf_counter
from uuid import UUID, uuid4

import numpy as np
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from core.database import get_db
from core.rbac import require_role
from models.ml_experiment import MLExperiment, MLExperimentRun, MLExperimentMetric
from models.active_model_version import ActiveModelVersion
from models.audit_log import AuditLog
from core.artifact_integrity import artifact_checks, artifact_integrity, model_parameters
from core.training_evidence import prepare_training_data

router = APIRouter(prefix="/mlops/training", tags=["MLOps Training"])
logger = structlog.get_logger()


class TrainingRequest(BaseModel):
    samples: int = Field(default=200, ge=50, le=2000)
    noise: float = Field(default=0.15, ge=0, le=2)
    seed: int = Field(default=42, ge=0, le=2_147_483_647)
    learning_rate: float = Field(default=0.05, gt=0, le=0.2)
    epochs: int = Field(default=200, ge=10, le=1000)
    x_values: list[float] | None = Field(default=None, min_length=50, max_length=2000)
    y_values: list[float] | None = Field(default=None, min_length=50, max_length=2000)

    @model_validator(mode="after")
    def validate_uploaded_dataset(self):
        if (self.x_values is None) != (self.y_values is None):
            raise ValueError("x_values and y_values must be provided together")
        if self.x_values is not None:
            if len(self.x_values) != len(self.y_values or []):
                raise ValueError("x_values and y_values must have equal lengths")
            if not all(math.isfinite(value) for value in self.x_values + (self.y_values or [])):
                raise ValueError("Dataset values must be finite numbers")
        return self


@router.post("/experiments/{experiment_id}/run", status_code=201)
async def train_regression(
    experiment_id: str,
    config: TrainingRequest,
    user=Depends(require_role("admin", "developer")),
    db: AsyncSession = Depends(get_db),
):
    try:
        experiment_id = str(UUID(experiment_id))
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid experiment ID")
    experiment = await db.get(MLExperiment, experiment_id)
    if experiment is None:
        raise HTTPException(status_code=404, detail="Experiment not found")

    revision = os.getenv('RENDER_GIT_COMMIT', '')
    revision = revision if re.fullmatch(r'[a-fA-F0-9]{40}', revision) else None
    try:
        x, y, train, test, dataset_version, evidence = prepare_training_data(config)
    except (ValueError, OverflowError):
        raise HTTPException(status_code=422, detail="Invalid training dataset") from None
    dataset_source = evidence["dataset_source"]
    sample_count = evidence["sample_count"]
    cutoff = evidence["train_samples"]
    started = perf_counter()
    run = MLExperimentRun(
        experiment_id=experiment_id,
        created_by=str(user.id),
        status="running",
        git_commit_sha=revision,
        started_at=datetime.now(timezone.utc),
        dataset_version=dataset_version,
        hyperparameters={
            **config.model_dump(exclude={"x_values", "y_values"}),
            "algorithm": "numpy_gradient_descent",
            "dataset": dataset_source,
            "training_evidence": evidence,
        },
    )
    try:
        db.add(run)
        await db.flush()
        # Standardized inputs keep bounded gradient descent stable.
        mean, std = float(x[train].mean()), float(x[train].std())
        if not math.isfinite(mean) or not math.isfinite(std) or std < 1e-12:
            raise ValueError("Degenerate training data")
        xt = (x[train] - mean) / std
        xv = (x[test] - mean) / std
        weight, bias = 0.0, 0.0
        for _ in range(config.epochs):
            error = weight * xt + bias - y[train]
            weight -= config.learning_rate * float(2 * np.mean(error * xt))
            bias -= config.learning_rate * float(2 * np.mean(error))
        prediction = weight * xv + bias
        residual = y[test] - prediction
        mae = float(np.mean(np.abs(residual)))
        rmse = float(np.sqrt(np.mean(residual ** 2)))
        denominator = float(np.sum((y[test] - np.mean(y[test])) ** 2))
        r2 = float(1 - np.sum(residual ** 2) / denominator) if denominator > 0 else 0.0
        if not all(math.isfinite(v) for v in (weight, bias, mae, rmse, r2)):
            raise ValueError("Training produced non-finite results")
        # Portable model artifact persisted in PostgreSQL JSONB (not ephemeral disk).
        artifact = {
            "schema_version": 1,
            "algorithm": "numpy_gradient_descent",
            "features": ["x"],
            "target": "y",
            "parameters": {
                "weight": float(weight), "bias": float(bias),
                "input_mean": mean, "input_std": std,
            },
        }
        canonical = json.dumps(artifact, sort_keys=True, separators=(",", ":"), allow_nan=False)
        run.hyperparameters = {
            **run.hyperparameters,
            "model_artifact": artifact,
            "artifact_sha256": hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
        }
        for name, value in (("mae", mae), ("rmse", rmse), ("r2", r2)):
            db.add(MLExperimentMetric(run_id=run.id, name=name, value=value, step=config.epochs))
        run.status = "completed"
        run.finished_at = datetime.now(timezone.utc)
        await db.commit()
    except ValueError:
        await db.rollback()
        raise HTTPException(status_code=422, detail="Training data produced invalid model parameters or metrics") from None
    except BaseException:
        await db.rollback()
        raise
    return {
        "run_id": run.id, "experiment_id": experiment_id, "status": run.status,
        "dataset": dataset_source, "train_samples": cutoff,
        "test_samples": sample_count - cutoff,
        "metrics": {"mae": mae, "rmse": rmse, "r2": r2},
        "duration_ms": round((perf_counter() - started) * 1000, 2),
    }


@router.get("/experiments/{experiment_id}/artifact-versions")
async def list_artifact_versions(
    experiment_id: str,
    user=Depends(require_role("admin", "developer")),
    db: AsyncSession = Depends(get_db),
):
    """Read-only catalog of immutable training run artifacts; no active version changes."""
    try:
        experiment_id = str(UUID(experiment_id))
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid experiment ID")
    if await db.get(MLExperiment, experiment_id) is None:
        raise HTTPException(status_code=404, detail="Experiment not found")
    result = await db.execute(
        select(MLExperimentRun)
        .where(MLExperimentRun.experiment_id == experiment_id, MLExperimentRun.status == "completed")
        .order_by(MLExperimentRun.created_at.desc(), MLExperimentRun.id.desc())
        .limit(100)
    )
    pointer = await db.get(ActiveModelVersion, experiment_id)
    active_id = pointer.run_id if pointer else None
    runs = list(result.scalars())
    # Preserve visibility of an older active version outside the latest 100 runs.
    if active_id and not any(run.id == active_id for run in runs):
        active_run = await db.get(MLExperimentRun, active_id)
        if active_run is not None and active_run.experiment_id == experiment_id:
            runs.append(active_run)
    versions = []
    for run in runs:
        data = run.hyperparameters if isinstance(run.hyperparameters, dict) else {}
        artifact, digest = data.get("model_artifact"), data.get("artifact_sha256")
        checks = artifact_checks(run)
        if not checks["artifact_present"] and run.id != active_id:
            continue
        versions.append({
            "version_id": run.id,
            "run_id": run.id,
            "artifact_sha256": digest if isinstance(digest, str) else None,
            "integrity_ok": checks["integrity_ok"],
            "eligible_for_activation_review": all(checks.values()),
            "schema_version": artifact.get("schema_version") if isinstance(artifact, dict) else None,
            "dataset_version": run.dataset_version,
            "git_commit_sha": run.git_commit_sha,
            "created_at": run.created_at,
            "active": run.id == active_id,
        })
    return {"experiment_id": experiment_id, "versions": versions,
            "active_version_id": active_id,
            "active_version_valid": any(v["active"] and v["eligible_for_activation_review"] for v in versions) if active_id else None,
            "rollback_supported": any(not v["active"] and v["eligible_for_activation_review"] for v in versions)}




@router.get("/experiments/{experiment_id}/rollback-preview/{target_run_id}")
async def rollback_preview(
    experiment_id: str,
    target_run_id: str,
    user=Depends(require_role("admin", "developer")),
    db: AsyncSession = Depends(get_db),
):
    """Read-only integrity and ownership preflight; never switches active models."""
    try:
        eid, rid = str(UUID(experiment_id)), str(UUID(target_run_id))
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid UUID")
    if await db.get(MLExperiment, eid) is None:
        raise HTTPException(status_code=404, detail="Experiment not found")
    run = await db.get(MLExperimentRun, rid)
    if run is None or run.experiment_id != eid:
        raise HTTPException(status_code=404, detail="Run not found in experiment")
    checks = artifact_checks(run)
    return {"experiment_id": eid, "target_run_id": rid, "checks": checks,
            "eligible_for_activation_review": all(checks.values()),
            "active_version_changed": False, "artifact_deployed": False}

@router.get("/runs/{run_id}/artifact")
async def get_training_artifact(
    run_id: str,
    user=Depends(require_role("admin", "developer")),
    db: AsyncSession = Depends(get_db),
):
    try:
        run_id = str(UUID(run_id))
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid run ID")
    run = await db.get(MLExperimentRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    if run.status != "completed":
        raise HTTPException(status_code=409, detail="Training run is not completed")
    params = run.hyperparameters if isinstance(run.hyperparameters, dict) else {}
    artifact = params.get("model_artifact")
    digest = params.get("artifact_sha256")
    if not isinstance(artifact, dict) or not isinstance(digest, str):
        raise HTTPException(status_code=404, detail="No stored artifact for this run")
    if not artifact_integrity(artifact, digest):
        raise HTTPException(status_code=409, detail="Artifact integrity check failed")
    return {"run_id": run.id, "git_commit_sha": run.git_commit_sha,
            "dataset_version": run.dataset_version, "artifact": artifact,
            "sha256": digest}


class InferenceRequest(BaseModel):
    values: list[float] = Field(min_length=1, max_length=1000)


@router.post("/runs/{run_id}/predict")
async def predict_from_training_run(
    run_id: str,
    request: InferenceRequest,
    user=Depends(require_role("admin", "developer")),
    db: AsyncSession = Depends(get_db),
):
    try:
        run_id = str(UUID(run_id))
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid run ID")
    run = await db.get(MLExperimentRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    if run.status != "completed":
        raise HTTPException(status_code=409, detail="Training run is not completed")
    stored = run.hyperparameters if isinstance(run.hyperparameters, dict) else {}
    artifact, digest = stored.get("model_artifact"), stored.get("artifact_sha256")
    if not isinstance(artifact, dict) or not isinstance(digest, str):
        raise HTTPException(status_code=404, detail="Model artifact not available")
    try:
        if not artifact_integrity(artifact, digest):
            raise HTTPException(status_code=409, detail="Artifact integrity check failed")
        weight, bias, mean, std = model_parameters(artifact)
        if not all(math.isfinite(v) for v in request.values):
            raise ValueError("Non-finite input")
        predictions = [weight * ((v - mean) / std) + bias for v in request.values]
        if not all(math.isfinite(v) for v in predictions):
            raise ValueError("Non-finite prediction")
    except (KeyError, TypeError, ValueError, OverflowError):
        raise HTTPException(status_code=422, detail="Invalid model artifact or input")
    # Capture scalar evidence before any rollback expires ORM attributes.
    resolved_run_id = run.id
    drift_recorded = False
    # Keep only batch aggregates, never raw input values. A failed telemetry write
    # must not turn a valid prediction into a failed inference request.
    try:
        values = np.asarray(request.values, dtype=float)
        batch_mean = float(np.mean(values))
        batch_std = float(np.std(values))
        if not math.isfinite(batch_mean) or not math.isfinite(batch_std):
            raise ValueError("Invalid batch moments")
        outlier_count = int(np.count_nonzero(np.abs((values - mean) / std) > 3.0))
        await db.execute(text("""
            INSERT INTO mlops_input_drift_batches
                (id, run_id, sample_count, input_mean, input_std, outlier_count, created_at)
            VALUES (:id, :run_id, :n, :mean, :std, :outliers, :created_at)
        """), {
            "id": str(uuid4()), "run_id": resolved_run_id, "n": len(request.values),
            "mean": batch_mean, "std": batch_std, "outliers": outlier_count,
            "created_at": datetime.now(timezone.utc),
        })
        await db.commit()
        drift_recorded = True
    except Exception as exc:
        logger.warning("inference_drift_write_failed", error_type=type(exc).__name__)
        try:
            await db.rollback()
        except Exception as rollback_exc:
            logger.warning("inference_drift_rollback_failed", error_type=type(rollback_exc).__name__)
            # Do not keep using a session with an uncertain transaction state.
            # Dependency teardown will close it; no ORM access below.
            raise HTTPException(status_code=503, detail="Inference persistence unavailable") from None

    return {"run_id": resolved_run_id, "artifact_sha256": digest,
            "predictions": predictions, "count": len(predictions),
            "drift_recorded": drift_recorded}


@router.get("/runs/{run_id}/input-drift")
async def input_drift_summary(
    run_id: str,
    user=Depends(require_role("admin", "developer")),
    db: AsyncSession = Depends(get_db),
):
    """Compare recent aggregate inference inputs with the run's training baseline."""
    try:
        rid = str(UUID(run_id))
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid run ID")
    run = await db.get(MLExperimentRun, rid)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    if run.status != "completed":
        raise HTTPException(status_code=409, detail="Training run is not completed")
    stored = run.hyperparameters if isinstance(run.hyperparameters, dict) else {}
    artifact = stored.get("model_artifact")
    try:
        if not artifact_integrity(artifact, stored.get("artifact_sha256")):
            raise ValueError("Invalid baseline integrity")
        _, _, baseline_mean, baseline_std = model_parameters(artifact)
    except (TypeError, KeyError, ValueError):
        raise HTTPException(status_code=409, detail="Training baseline is unavailable")
    since = datetime.now(timezone.utc) - timedelta(days=30)
    rows = (await db.execute(text("""
        SELECT sample_count, input_mean, input_std, outlier_count
        FROM mlops_input_drift_batches
        WHERE run_id = :run_id AND created_at >= :since
    """), {"run_id": rid, "since": since})).mappings().all()
    n = sum(int(row["sample_count"]) for row in rows)
    batch_count = len(rows)
    if n == 0:
        return {
            "run_id": rid, "window_days": 30, "status": "no_inference_data",
            "batch_count": 0, "sample_count": 0, "baseline_mean": baseline_mean,
            "baseline_std": baseline_std, "observed_mean": None, "observed_std": None,
            "mean_shift_in_std": None, "std_ratio": None, "outlier_rate": None,
            "signals": [],
            "privacy": "Only aggregate counts and moments are stored; raw inputs are not retained.",
        }
    observed_mean = sum(int(row["sample_count"]) * float(row["input_mean"]) for row in rows) / n
    variance = sum(
        int(row["sample_count"]) * (
            float(row["input_std"]) ** 2 + (float(row["input_mean"]) - observed_mean) ** 2
        ) for row in rows
    ) / n
    observed_std = math.sqrt(max(variance, 0.0))
    mean_shift = abs(observed_mean - baseline_mean) / baseline_std
    std_ratio = observed_std / baseline_std
    outlier_rate = sum(int(row["outlier_count"]) for row in rows) / n
    thresholds = {"minimum_samples": 30, "mean_shift_standard_deviations": 1.0, "std_ratio_outside": [0.67, 1.5], "outlier_rate": 0.05}
    signals = []
    if mean_shift > thresholds["mean_shift_standard_deviations"]:
        signals.append("mean_shift")
    if std_ratio < thresholds["std_ratio_outside"][0] or std_ratio > thresholds["std_ratio_outside"][1]:
        signals.append("variance_shift")
    if outlier_rate > thresholds["outlier_rate"]:
        signals.append("high_outlier_rate")
    state = "insufficient_data" if n < thresholds["minimum_samples"] else "drift_detected" if signals else "within_expected_range"
    return {
        "run_id": rid, "window_days": 30, "status": state, "batch_count": batch_count,
        "sample_count": n, "baseline_mean": baseline_mean, "baseline_std": baseline_std,
        "observed_mean": observed_mean, "observed_std": observed_std,
        "mean_shift_in_std": mean_shift, "std_ratio": std_ratio, "outlier_rate": outlier_rate,
        "signals": signals, "thresholds": thresholds,
        "privacy": "Only aggregate counts and moments are stored; raw inputs are not retained.",
        "note": "Heuristic input-distribution monitoring, not a statistical guarantee or model-quality alert.",
    }


@router.get("/experiments/{experiment_id}/active-version")
async def get_active_version(
    experiment_id: str,
    user=Depends(require_role("admin", "developer")),
    db: AsyncSession = Depends(get_db),
):
    try:
        eid = str(UUID(experiment_id))
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid experiment ID")
    if await db.get(MLExperiment, eid) is None:
        raise HTTPException(status_code=404, detail="Experiment not found")
    pointer = await db.get(ActiveModelVersion, eid)
    return {"experiment_id": eid, "active_run_id": pointer.run_id if pointer else None,
            "activated_at": pointer.activated_at if pointer else None}


@router.post("/experiments/{experiment_id}/active-version/{run_id}")
async def activate_model_version(
    experiment_id: str,
    run_id: str,
    user=Depends(require_role("admin")),
    db: AsyncSession = Depends(get_db),
):
    """Admin-only atomic pointer switch; does not deploy an artifact."""
    try:
        eid, rid = str(UUID(experiment_id)), str(UUID(run_id))
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid ID")
    # Lock experiment to serialize competing activation requests, including initial activation.
    experiment = (await db.execute(
        select(MLExperiment).where(MLExperiment.id == eid).with_for_update()
    )).scalar_one_or_none()
    if experiment is None:
        raise HTTPException(status_code=404, detail="Experiment not found")
    run = await db.get(MLExperimentRun, rid)
    if run is None or run.experiment_id != eid:
        raise HTTPException(status_code=404, detail="Run not found in experiment")
    if not all(artifact_checks(run).values()):
        raise HTTPException(status_code=409, detail="Unsupported or corrupted model artifact")
    pointer = await db.get(ActiveModelVersion, eid)
    previous_run_id = pointer.run_id if pointer else None
    if pointer is None:
        pointer = ActiveModelVersion(experiment_id=eid, run_id=rid, activated_by=str(user.id))
        db.add(pointer)
    else:
        pointer.run_id = rid
        pointer.activated_by = str(user.id)
        pointer.activated_at = datetime.now(timezone.utc)
    db.add(AuditLog(event_type="mlops_active_version_changed", user_id=str(user.id)))
    await db.commit()
    return {"experiment_id": eid, "previous_run_id": previous_run_id,
            "active_run_id": rid, "artifact_deployed": False}


@router.post("/experiments/{experiment_id}/predict-active")
async def predict_active_model(
    experiment_id: str,
    request: InferenceRequest,
    user=Depends(require_role("admin", "developer")),
    db: AsyncSession = Depends(get_db),
):
    """Resolve the durable active run and reuse artifact-verified inference."""
    try:
        eid = str(UUID(experiment_id))
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid experiment ID")
    if await db.get(MLExperiment, eid) is None:
        raise HTTPException(status_code=404, detail="Experiment not found")
    pointer = await db.get(ActiveModelVersion, eid)
    if pointer is None:
        raise HTTPException(status_code=409, detail="No active model version selected")
    run = await db.get(MLExperimentRun, pointer.run_id)
    if run is None or run.experiment_id != eid:
        raise HTTPException(status_code=409, detail="Active model version is inconsistent")
    resolved_run_id = run.id
    result = await predict_from_training_run(resolved_run_id, request, user=user, db=db)
    return {"experiment_id": eid, "active_run_id": resolved_run_id, **result}
