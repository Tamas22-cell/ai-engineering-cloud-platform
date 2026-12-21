from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from api.experiments import RunCreate, RunStatusUpdate, MetricCreate, update_run_status, record_metric
from api.training import TrainingRequest
from core.training_evidence import prepare_training_data

RID = "00000000-0000-0000-0000-000000000001"


@pytest.mark.parametrize("key", ["model_artifact","artifact_sha256","training_evidence","adapter_evaluation_report_sha256"])
def test_manual_run_cannot_claim_server_artifact_metadata(key):
    with pytest.raises(ValidationError):
        RunCreate(hyperparameters={key:"fixture"})


@pytest.mark.asyncio
async def test_status_uses_fresh_locked_run():
    run = SimpleNamespace(id=RID,status="running",finished_at=None)
    db = AsyncMock()
    db.get.return_value = run
    result = await update_run_status(RID,RunStatusUpdate(status="completed"),user=None,db=db)
    assert result["status"]=="completed"
    assert db.get.await_args.kwargs == {"with_for_update":True,"populate_existing":True}
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize("status",["completed","failed","cancelled"])
async def test_terminal_metric_rejected_after_locked_read(status):
    db=AsyncMock()
    db.get.return_value=SimpleNamespace(status=status)
    db.add=Mock()
    with pytest.raises(HTTPException) as exc:
        await record_metric(RID,MetricCreate(name="mae",value=0.1),user=None,db=db)
    assert exc.value.status_code==409
    assert db.get.await_args.kwargs=={"with_for_update":True,"populate_existing":True}
    db.add.assert_not_called()


def test_dataset_identity_tracks_actual_data_and_split_not_training_parameters():
    base=prepare_training_data(TrainingRequest())
    same=prepare_training_data(TrainingRequest(epochs=300))
    assert base[4:]==same[4:]
    for config in [TrainingRequest(samples=201),TrainingRequest(noise=0.2),TrainingRequest(seed=43)]:
        assert prepare_training_data(config)[4]!=base[4]
    x=list(range(50))
    y=[2*v for v in x]
    left=prepare_training_data(TrainingRequest(x_values=x,y_values=y,seed=1))
    right=prepare_training_data(TrainingRequest(x_values=x,y_values=y,seed=2))
    assert left[5]["dataset_sha256"]==right[5]["dataset_sha256"]
    assert left[5]["split_sha256"]!=right[5]["split_sha256"]
    assert left[4]!=right[4]
