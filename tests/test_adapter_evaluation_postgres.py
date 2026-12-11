"""Real PostgreSQL integration test against migrated CI database.

Uses an outer transaction that is rolled back, so no test data survives.
"""
import os
from uuid import uuid4
from types import SimpleNamespace

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from api.experiments import AdapterEvaluationImport, import_adapter_evaluation
from models.user import User
from models.model_registry import RegisteredModel
from models.ml_experiment import MLExperiment, MLExperimentRun, MLExperimentMetric
from models.audit_log import AuditLog


@pytest.mark.asyncio
async def test_adapter_metrics_commit_and_readback_postgresql():
    url = os.getenv("DATABASE_URL", "")
    if not url.startswith("postgresql+asyncpg://"):
        pytest.skip("Requires migrated asyncpg PostgreSQL (provided by CI)")
    engine = create_async_engine(url, pool_pre_ping=True)
    suffix = uuid4().hex
    try:
        async with engine.connect() as conn:
            outer = await conn.begin()
            try:
                async with AsyncSession(bind=conn, expire_on_commit=False, join_transaction_mode="create_savepoint") as db:
                    user = User(email=f"adapter-ci-{suffix}@example.invalid", hashed_password="not-a-login", role="developer")
                    db.add(user)
                    await db.flush()
                    model = RegisteredModel(name=f"adapter-ci-{suffix}", version="v1", framework="peft", created_by=user.id)
                    db.add(model)
                    await db.flush()
                    experiment = MLExperiment(name="adapter-eval", model_id=model.id, created_by=user.id)
                    db.add(experiment)
                    await db.flush()
                    run = MLExperimentRun(experiment_id=experiment.id, status="running", dataset_version="eval-v1", created_by=user.id)
                    db.add(run)
                    await db.flush()
                    report = AdapterEvaluationImport(
                        schema_version=1, type="adapter_evaluation_record",
                        base_model_id="test/model", training_dataset_id="train-v1",
                        evaluation_dataset_id="eval-v1", method="lora",
                        evaluator_id="exact-match-v1",
                        metrics={"exact_match": 0.75, "sample_count": 4.0},
                        report_sha256="a" * 64, adapter_manifest_sha256="b" * 64,
                        evaluation_performed_by_this_module=True,
                    )
                    result = await import_adapter_evaluation(run.id, report, user=SimpleNamespace(id=user.id), db=db)
                    assert result["external_report_verified"] is False
                    saved_run = await db.get(MLExperimentRun, run.id, populate_existing=True)
                    assert saved_run.hyperparameters["adapter_evaluation_report_sha256"] == "a" * 64
                    rows = (await db.execute(select(MLExperimentMetric).where(MLExperimentMetric.run_id == run.id))).scalars().all()
                    assert {row.name: row.value for row in rows} == {"exact_match": 0.75, "sample_count": 4.0}
                    audits = (await db.execute(select(AuditLog).where(AuditLog.event_type == f"mlops.adapter_evaluation.imported:{run.id}"))).scalars().all()
                    assert len(audits) == 1
            finally:
                await outer.rollback()
    finally:
        await engine.dispose()
