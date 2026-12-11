"""Adapter metric import endpoint behavior tests with a mocked async DB session.

These are not live PostgreSQL integration tests.
"""
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException

from api.experiments import AdapterEvaluationImport, import_adapter_evaluation
from models.ml_experiment import MLExperimentMetric


RUN_ID = "00000000-0000-0000-0000-000000000001"


def report(**changes):
    payload = {
        "schema_version": 1,
        "type": "adapter_evaluation_record",
        "base_model_id": "test/model",
        "training_dataset_id": "train-v1",
        "evaluation_dataset_id": "eval-v1",
        "method": "lora",
        "evaluator_id": "exact-match-v1",
        "metrics": {"exact_match": 0.75, "sample_count": 4.0},
        "report_sha256": "a" * 64,
        "adapter_manifest_sha256": "b" * 64,
        "evaluation_performed_by_this_module": True,
    }
    payload.update(changes)
    return AdapterEvaluationImport(**payload)


def fake_db(run):
    db = SimpleNamespace(
        get=AsyncMock(return_value=run),
        add=MagicMock(),
        commit=AsyncMock(),
    )
    return db


@pytest.mark.asyncio
async def test_import_persists_metrics_and_audit():
    run = SimpleNamespace(status="running", dataset_version="eval-v1", hyperparameters={})
    db = fake_db(run)
    result = await import_adapter_evaluation(RUN_ID, report(), user=SimpleNamespace(id="user-1"), db=db)
    assert result["recorded_metrics"] == ["exact_match", "sample_count"]
    assert result["external_report_verified"] is False
    assert run.hyperparameters["adapter_evaluation_report_sha256"] == "a" * 64
    metrics = [call.args[0] for call in db.add.call_args_list if isinstance(call.args[0], MLExperimentMetric)]
    assert {metric.name: metric.value for metric in metrics} == {"exact_match": 0.75, "sample_count": 4.0}
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize("run,changes,expected_status", [
    (None, {}, 404),
    (SimpleNamespace(status="completed", dataset_version="eval-v1", hyperparameters={}), {}, 409),
    (SimpleNamespace(status="running", dataset_version="other", hyperparameters={}), {}, 409),
    (SimpleNamespace(status="running", dataset_version="eval-v1", hyperparameters={}), {"training_dataset_id": "eval-v1"}, 422),
    (SimpleNamespace(status="running", dataset_version="eval-v1", hyperparameters={}), {"metrics": {"exact_match": 1.5, "sample_count": 4.0}}, 422),
    (SimpleNamespace(status="running", dataset_version="eval-v1", hyperparameters={"adapter_evaluation_report_sha256": "old"}), {}, 409),
])
async def test_rejected_imports_do_not_write(run, changes, expected_status):
    db = fake_db(run)
    with pytest.raises(HTTPException) as exc:
        await import_adapter_evaluation(RUN_ID, report(**changes), user=SimpleNamespace(id="user-1"), db=db)
    assert exc.value.status_code == expected_status
    db.add.assert_not_called()
    db.commit.assert_not_awaited()
