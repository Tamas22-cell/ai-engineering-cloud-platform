"""Experiment tracking request validation and route contract tests."""
import pytest
from pydantic import ValidationError

from api.experiments import MetricCreate, RunCreate, RunStatusUpdate, valid_id, router
from fastapi import HTTPException


def test_metric_rejects_nonfinite():
    for value in (float("nan"), float("inf"), float("-inf")):
        with pytest.raises(ValidationError):
            MetricCreate(name="loss", value=value)


def test_metric_rejects_negative_step():
    with pytest.raises(ValidationError):
        MetricCreate(name="loss", value=0.5, step=-1)


def test_run_metadata_accepts_hyperparameters():
    data = RunCreate(hyperparameters={"learning_rate": 0.001, "epochs": 10}, dataset_version="v1", git_commit_sha="a" * 40)
    assert data.hyperparameters["epochs"] == 10


def test_run_rejects_bad_commit_sha():
    with pytest.raises(ValidationError):
        RunCreate(git_commit_sha="not-a-sha")


def test_run_rejects_bad_status():
    with pytest.raises(ValidationError):
        RunStatusUpdate(status="unknown")


def test_uuid_validation():
    with pytest.raises(HTTPException) as error:
        valid_id("not-an-id")
    assert error.value.status_code == 422


def test_experiment_routes_registered():
    paths = {(route.path, next(iter(route.methods))) for route in router.routes if getattr(route, "methods", None)}
    assert ("/mlops/experiments", "GET") in paths
    assert ("/mlops/experiments/runs/{run_id}/metrics", "GET") in paths


from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from api.experiments import _staging_evidence, staging_readiness, promote_run_to_staging


RUN_ID = "00000000-0000-0000-0000-000000000001"
MODEL_ID = "00000000-0000-0000-0000-000000000002"


def staging_fixture(values, *, stage="development", status="completed", dataset="eval-v1", sha="a"*40):
    run = SimpleNamespace(id=RUN_ID, experiment_id="experiment", status=status,
                          dataset_version=dataset, git_commit_sha=sha)
    model = SimpleNamespace(id=MODEL_ID, stage=stage, name="fixture", version="v1")
    experiment = SimpleNamespace(model_id=MODEL_ID)
    rows = Mock()
    rows.scalars.return_value = [SimpleNamespace(name=name, value=value) for name, value in values]
    db = AsyncMock()
    db.get.side_effect = [run, experiment, model]
    db.execute.return_value = rows
    db.add = Mock()
    return db, run, model, experiment, rows


@pytest.mark.asyncio
@pytest.mark.parametrize("values,expected", [
    ([("MAE", 0.1)], True),
    ([("mae", 0.0)], True),
    ([("mae", 0.1), ("MAE", -0.5)], False),
    ([("mae", 0.1), ("mae", float("nan"))], False),
    ([("rmse", 0.1)], False),
])
async def test_latest_valid_nonnegative_mae_controls_readiness(values, expected):
    db, run, model, _, _ = staging_fixture(values)
    metrics, checks = await _staging_evidence(db, run, model)
    assert all(checks.values()) is expected
    assert ("mae" in metrics) is expected


@pytest.mark.asyncio
@pytest.mark.parametrize("changes", [
    {"stage": "staging"}, {"status": "running"}, {"dataset": "   "}, {"sha": "invalid"},
])
async def test_missing_staging_evidence_fails_closed(changes):
    db, run, model, _, _ = staging_fixture([("mae", 0.1)], **changes)
    _, checks = await _staging_evidence(db, run, model)
    assert not all(checks.values())


@pytest.mark.asyncio
async def test_preview_and_promotion_share_policy():
    values = [(" MAE ", 0.1)]
    db, run, model, experiment, rows = staging_fixture(values)
    preview = await staging_readiness(RUN_ID, db=db)
    assert preview["ready_for_staging_review"] is True
    db.get.side_effect = [run, experiment]
    db.execute.side_effect = [Mock(scalar_one_or_none=Mock(return_value=model)), rows]
    result = await promote_run_to_staging(RUN_ID, user=SimpleNamespace(id="admin"), db=db)
    assert result["model_stage"] == "staging"
    assert result["artifact_deployed"] is False
    assert db.add.call_args.args[0].event_type == f"mlops.staging.promoted:{MODEL_ID}:{RUN_ID}"
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_promotion_rejects_stale_valid_mae():
    db, run, model, experiment, rows = staging_fixture([("mae", 0.1), ("mae", -1)])
    preview = await staging_readiness(RUN_ID, db=db)
    assert preview["ready_for_staging_review"] is False
    db.get.side_effect = [run, experiment]
    db.execute.side_effect = [Mock(scalar_one_or_none=Mock(return_value=model)), rows]
    with pytest.raises(HTTPException) as exc:
        await promote_run_to_staging(RUN_ID, user=SimpleNamespace(id="admin"), db=db)
    assert exc.value.status_code == 409
    assert model.stage == "development"
    db.commit.assert_not_awaited()
    db.add.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize("extra", [
    [("rmse", -1)], [("rmse", float("inf"))], [("r2", float("nan"))],
    [("r2", 1.01)], [("rmse", 0.05)], [("rmse", 0.2), ("RMSE", -1)],
])
async def test_invalid_optional_metrics_block_preview_and_promotion(extra):
    db, run, model, experiment, rows = staging_fixture([("mae", 0.1)] + extra)
    preview = await staging_readiness(RUN_ID, db=db)
    assert preview["ready_for_staging_review"] is False
    db.get.side_effect = [run, experiment]
    db.execute.side_effect = [Mock(scalar_one_or_none=Mock(return_value=model)), rows]
    with pytest.raises(HTTPException) as exc:
        await promote_run_to_staging(RUN_ID, user=SimpleNamespace(id="admin"), db=db)
    assert exc.value.status_code == 409
    assert model.stage == "development"
    db.commit.assert_not_awaited()
    db.add.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize("extra", [[("rmse", 0.1), ("r2", 1)], [("rmse", 0.2), ("r2", -2)]])
async def test_consistent_optional_metrics_allow_staging_review(extra):
    db, run, model, _, _ = staging_fixture([("mae", 0.1)] + extra)
    _, checks = await _staging_evidence(db, run, model)
    assert all(checks.values())
