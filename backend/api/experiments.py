"""MLOps experiment tracking API. Independent from legacy model run routes."""
from datetime import datetime, timezone
from math import isfinite
import re
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from core.database import get_db
from core.rbac import require_role
from models.ml_experiment import MLExperiment, MLExperimentRun, MLExperimentMetric
from models.model_registry import RegisteredModel
from models.audit_log import AuditLog

router = APIRouter(dependencies=[Depends(require_role("admin", "developer", "viewer"))], prefix="/mlops/experiments", tags=["MLOps Experiments"])


class ExperimentCreate(BaseModel):
    # model_id is a domain field, not a Pydantic model namespace.
    model_config = {"protected_namespaces": ()}

    name: str = Field(min_length=1, max_length=160)
    model_id: str


class RunCreate(BaseModel):
    hyperparameters: dict = Field(default_factory=dict)
    dataset_version: str | None = Field(default=None, max_length=160)
    git_commit_sha: str | None = Field(default=None, pattern=r"^[0-9a-fA-F]{40}$")

    @field_validator("hyperparameters")
    @classmethod
    def reject_reserved_metadata(cls, value):
        reserved = {"model_artifact", "artifact_sha256", "training_evidence"}
        if reserved.intersection(value) or any(key.startswith("adapter_") for key in value):
            raise ValueError("Artifact and adapter evidence fields are server-managed")
        return value


class RunStatusUpdate(BaseModel):
    status: str = Field(pattern="^(pending|running|completed|failed|cancelled)$")


class MetricCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    value: float
    step: int = Field(default=0, ge=0)

    @field_validator("value")
    @classmethod
    def finite_value(cls, value: float) -> float:
        if not isfinite(value):
            raise ValueError("Metric must be finite")
        return value


def valid_id(value: str) -> str:
    try:
        return str(UUID(value))
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid UUID")


@router.get("")
async def list_experiments(limit: int = Query(50, ge=1, le=100), db: AsyncSession = Depends(get_db)):
    rows = await db.execute(select(MLExperiment).order_by(MLExperiment.created_at.desc()).limit(limit))
    return [{"id": e.id, "name": e.name, "model_id": e.model_id, "created_at": e.created_at} for e in rows.scalars()]


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_experiment(data: ExperimentCreate, user=Depends(require_role("admin", "developer")), db: AsyncSession = Depends(get_db)):
    if await db.get(RegisteredModel, valid_id(data.model_id)) is None:
        raise HTTPException(status_code=404, detail="Model not found")
    item = MLExperiment(name=data.name, model_id=data.model_id, created_by=str(user.id))
    db.add(item)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=409, detail="Experiment already exists for this model")
    await db.refresh(item)
    return {"id": item.id, "name": item.name, "model_id": item.model_id}


@router.get("/{experiment_id}/runs")
async def list_runs(experiment_id: str, limit: int = Query(50, ge=1, le=100), db: AsyncSession = Depends(get_db)):
    eid = valid_id(experiment_id)
    if await db.get(MLExperiment, eid) is None:
        raise HTTPException(status_code=404, detail="Experiment not found")
    rows = await db.execute(select(MLExperimentRun).where(MLExperimentRun.experiment_id == eid).order_by(MLExperimentRun.created_at.desc()).limit(limit))
    return [{"id": r.id, "experiment_id": r.experiment_id, "status": r.status, "hyperparameters": r.hyperparameters, "dataset_version": r.dataset_version, "git_commit_sha": r.git_commit_sha} for r in rows.scalars()]


@router.post("/{experiment_id}/runs", status_code=201)
async def create_run(experiment_id: str, data: RunCreate, user=Depends(require_role("admin", "developer")), db: AsyncSession = Depends(get_db)):
    eid = valid_id(experiment_id)
    if await db.get(MLExperiment, eid) is None:
        raise HTTPException(status_code=404, detail="Experiment not found")
    item = MLExperimentRun(experiment_id=eid, created_by=str(user.id), **data.model_dump())
    db.add(item)
    await db.commit()
    await db.refresh(item)
    return {"id": item.id, "experiment_id": item.experiment_id, "status": item.status}


@router.patch("/runs/{run_id}/status")
async def update_run_status(run_id: str, data: RunStatusUpdate, user=Depends(require_role("admin", "developer")), db: AsyncSession = Depends(get_db)):
    item = await db.get(MLExperimentRun, valid_id(run_id), with_for_update=True, populate_existing=True)
    if item is None:
        raise HTTPException(status_code=404, detail="Run not found")
    allowed_transitions = {
        "pending": {"running", "cancelled"},
        "running": {"completed", "failed", "cancelled"},
        "completed": set(),
        "failed": set(),
        "cancelled": set(),
    }
    if data.status not in allowed_transitions[item.status]:
        raise HTTPException(status_code=409, detail=f"Invalid run status transition: {item.status} -> {data.status}")
    if data.status == "running" and item.started_at is None:
        item.started_at = datetime.now(timezone.utc)
    if data.status in ("completed", "failed", "cancelled") and item.finished_at is None:
        item.finished_at = datetime.now(timezone.utc)
    item.status = data.status
    await db.commit()
    return {"id": item.id, "status": item.status}


@router.get("/runs/{run_id}/metrics")
async def list_metrics(run_id: str, limit: int = Query(100, ge=1, le=500), db: AsyncSession = Depends(get_db)):
    rid = valid_id(run_id)
    if await db.get(MLExperimentRun, rid) is None:
        raise HTTPException(status_code=404, detail="Run not found")
    rows = await db.execute(select(MLExperimentMetric).where(MLExperimentMetric.run_id == rid).order_by(MLExperimentMetric.recorded_at.asc(), MLExperimentMetric.id.asc()).limit(limit))
    return [{"id": m.id, "name": m.name, "value": m.value, "step": m.step} for m in rows.scalars()]


@router.post("/runs/{run_id}/metrics", status_code=201)
async def record_metric(run_id: str, data: MetricCreate, user=Depends(require_role("admin", "developer")), db: AsyncSession = Depends(get_db)):
    rid = valid_id(run_id)
    run = await db.get(MLExperimentRun, rid, with_for_update=True, populate_existing=True)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    if run.status in ("completed", "failed", "cancelled"):
        raise HTTPException(status_code=409, detail="Cannot record metrics for terminal run")
    metric = MLExperimentMetric(run_id=rid, **data.model_dump())
    db.add(metric)
    await db.commit()
    await db.refresh(metric)
    return {"id": metric.id, "run_id": rid, "name": metric.name, "value": metric.value, "step": metric.step}


async def _staging_evidence(db, run, model):
    """Single readiness policy shared by preview and the actual stage transition."""
    rows = await db.execute(
        select(MLExperimentMetric)
        .where(MLExperimentMetric.run_id == run.id)
        .order_by(MLExperimentMetric.recorded_at.asc(), MLExperimentMetric.id.asc())
    )
    latest = {}
    for item in rows.scalars():
        name = item.name.strip().lower()
        if name in {"mae", "rmse", "r2"}:
            latest[name] = item.value
    metrics = {name: value for name, value in latest.items()
               if isfinite(value) and (name == "r2" or value >= 0)}
    checks = {
        "development_model": model.stage == "development",
        "completed_run": run.status == "completed",
        "mae_present": "mae" in metrics,
        # Optional regression metrics must not contradict readiness when present.
        "reported_metrics_valid": len(metrics) == len(latest),
        "r2_upper_bound_valid": "r2" not in metrics or metrics["r2"] <= 1,
        "error_metrics_consistent": ("mae" not in metrics or "rmse" not in metrics
                                     or metrics["rmse"] >= metrics["mae"]
                                     or abs(metrics["rmse"] - metrics["mae"]) <= 1e-12 * max(metrics["mae"], metrics["rmse"])),
        "dataset_version_present": bool(run.dataset_version and run.dataset_version.strip()),
        "git_commit_present": bool(run.git_commit_sha and re.fullmatch(r"[0-9a-fA-F]{40}", run.git_commit_sha)),
    }
    return metrics, checks


@router.get("/runs/{run_id}/staging-readiness")
async def staging_readiness(run_id: str, db: AsyncSession = Depends(get_db)):
    """Read-only staging readiness check; does not promote or deploy models."""
    run = await db.get(MLExperimentRun, valid_id(run_id))
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    experiment = await db.get(MLExperiment, run.experiment_id)
    if experiment is None:
        raise HTTPException(status_code=404, detail="Experiment not found")
    model = await db.get(RegisteredModel, experiment.model_id)
    if model is None:
        raise HTTPException(status_code=404, detail="Registered model not found")
    metrics, checks = await _staging_evidence(db, run, model)
    return {
        "run_id": run.id,
        "model_id": model.id,
        "model_name": model.name,
        "model_version": model.version,
        "model_stage": model.stage,
        "metrics": metrics,
        "checks": checks,
        "ready_for_staging_review": all(checks.values()),
        "deployed": False,
    }


@router.post("/runs/{run_id}/promote-to-staging")
async def promote_run_to_staging(
    run_id: str,
    user=Depends(require_role("admin")),
    db: AsyncSession = Depends(get_db),
):
    """Admin-only, transactional registry stage transition; not an artifact deployment."""
    rid = valid_id(run_id)
    run = await db.get(MLExperimentRun, rid)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    experiment = await db.get(MLExperiment, run.experiment_id)
    if experiment is None:
        raise HTTPException(status_code=404, detail="Experiment not found")
    row = await db.execute(
        select(RegisteredModel).where(RegisteredModel.id == experiment.model_id).with_for_update()
    )
    model = row.scalar_one_or_none()
    if model is None:
        raise HTTPException(status_code=404, detail="Registered model not found")
    if model.stage != "development":
        raise HTTPException(status_code=409, detail="Only development models can be promoted to staging")
    _, checks = await _staging_evidence(db, run, model)
    if not all(checks.values()):
        raise HTTPException(status_code=409, detail="Run failed staging readiness checks")
    model.stage = "staging"
    db.add(AuditLog(event_type=f"mlops.staging.promoted:{model.id}:{rid}", user_id=str(user.id)))
    await db.commit()
    return {
        "run_id": rid,
        "model_id": model.id,
        "model_stage": model.stage,
        "promoted_by": str(user.id),
        "audit_logged": True,
        "artifact_deployed": False,
    }


class AdapterEvaluationImport(BaseModel):
    """External GPU evaluation report. Values are user-supplied, not attested."""
    model_config = {"protected_namespaces": ()}

    schema_version: int = Field(ge=1, le=1)
    type: str = Field(pattern="^adapter_evaluation_record$")
    base_model_id: str = Field(min_length=1, max_length=256)
    training_dataset_id: str = Field(min_length=1, max_length=512)
    evaluation_dataset_id: str = Field(min_length=1, max_length=512)
    method: str = Field(pattern="^(lora|qlora)$")
    evaluator_id: str = Field(min_length=1, max_length=160)
    metrics: dict[str, float] = Field(min_length=1, max_length=32)
    report_sha256: str = Field(pattern="^[0-9a-f]{64}$")
    adapter_manifest_sha256: str = Field(pattern="^[0-9a-f]{64}$")
    evaluation_performed_by_this_module: bool

    @field_validator("metrics")
    @classmethod
    def validate_metrics(cls, values: dict[str, float]) -> dict[str, float]:
        if any(not name or len(name) > 80 or not isfinite(value) for name, value in values.items()):
            raise ValueError("Invalid metric name or value")
        return values


@router.post("/runs/{run_id}/adapter-evaluation", status_code=201)
async def import_adapter_evaluation(
    run_id: str,
    data: AdapterEvaluationImport,
    user=Depends(require_role("admin", "developer")),
    db: AsyncSession = Depends(get_db),
):
    """Record external adapter metrics against a running experiment run.

    Does not verify external report authenticity or trigger model promotion.
    """
    rid = valid_id(run_id)
    run = await db.get(MLExperimentRun, rid, with_for_update=True, populate_existing=True)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    if run.status != "running":
        raise HTTPException(status_code=409, detail="Adapter evaluation import requires a running run")
    if run.dataset_version != data.evaluation_dataset_id:
        raise HTTPException(status_code=409, detail="Run dataset version must match evaluation dataset ID")
    if data.training_dataset_id == data.evaluation_dataset_id:
        raise HTTPException(status_code=422, detail="Training and evaluation dataset IDs must differ")
    if not data.evaluation_performed_by_this_module:
        raise HTTPException(status_code=422, detail="Report must originate from actual evaluation")
    if not set(data.metrics).issubset({"exact_match", "sample_count"}):
        raise HTTPException(status_code=422, detail="Only exact_match and sample_count metrics are accepted")
    if "exact_match" not in data.metrics or not 0 <= data.metrics["exact_match"] <= 1:
        raise HTTPException(status_code=422, detail="exact_match must be between zero and one")
    if "sample_count" not in data.metrics or data.metrics["sample_count"] < 1 or not data.metrics["sample_count"].is_integer():
        raise HTTPException(status_code=422, detail="sample_count must be a positive integer")
    previous = run.hyperparameters or {}
    if previous.get("adapter_evaluation_report_sha256"):
        raise HTTPException(status_code=409, detail="This run already has an imported adapter evaluation")
    run.hyperparameters = {
        **previous,
        "adapter_evaluation_report_sha256": data.report_sha256,
        "adapter_manifest_sha256": data.adapter_manifest_sha256,
        "adapter_base_model_id": data.base_model_id,
        "adapter_method": data.method,
        "adapter_evaluator_id": data.evaluator_id,
        "adapter_training_dataset_id": data.training_dataset_id,
        "adapter_metrics_unverified": True,
    }
    for name, value in data.metrics.items():
        db.add(MLExperimentMetric(run_id=rid, name=name, value=value, step=0))
    db.add(AuditLog(event_type=f"mlops.adapter_evaluation.imported:{rid}", user_id=str(user.id)))
    await db.commit()
    return {
        "run_id": rid,
        "report_sha256": data.report_sha256,
        "recorded_metrics": sorted(data.metrics),
        "external_report_verified": False,
        "model_deployed": False,
    }
