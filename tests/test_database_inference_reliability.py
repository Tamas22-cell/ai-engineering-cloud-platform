"""Database configuration and inference rollback regression checks."""
import hashlib
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from pydantic import ValidationError

from api.training import InferenceRequest, predict_from_training_run, predict_active_model
from core.config import Settings


@pytest.mark.parametrize("key,value",[
    ("database_pool_size",0),("database_pool_size",33),
    ("database_max_overflow",-1),("database_max_overflow",33),
    ("database_pool_timeout",0),("database_pool_timeout",31),
])
def test_pool_settings_bounds(key,value):
    with pytest.raises(ValidationError):
        Settings(_env_file=None,**{key:value})


def test_default_pool_budget_preserved():
    config=Settings(_env_file=None)
    assert (config.database_pool_size,config.database_max_overflow,config.database_pool_timeout)==(5,10,5)


class ExpiringRun:
    def __init__(self):
        self._id=str(uuid4())
        self.experiment_id=str(uuid4())
        self.expired=False
        self.status="completed"
        artifact={"schema_version":1,"algorithm":"numpy_gradient_descent","features":["x"],"target":"y",
                  "parameters":{"weight":2.0,"bias":1.0,"input_mean":0.0,"input_std":1.0}}
        digest=hashlib.sha256(json.dumps(artifact,sort_keys=True,separators=(",",":")).encode()).hexdigest()
        self.hyperparameters={"model_artifact":artifact,"artifact_sha256":digest}

    @property
    def id(self):
        if self.expired:
            raise RuntimeError("ORM attribute expired after rollback")
        return self._id


@pytest.mark.asyncio
@pytest.mark.parametrize("active",[False,True])
async def test_prediction_survives_telemetry_rollback(active):
    run=ExpiringRun()
    db=AsyncMock()
    db.get.side_effect=[SimpleNamespace(),SimpleNamespace(run_id=run.id),run,run] if active else [run]
    db.execute.side_effect=RuntimeError("private diagnostic")
    async def rollback():
        run.expired=True
    db.rollback.side_effect=rollback
    request=InferenceRequest(values=[0,2])
    if active:
        response=await predict_active_model(run.experiment_id,request,user=None,db=db)
        assert response["active_run_id"]==run._id
    else:
        response=await predict_from_training_run(run.id,request,user=None,db=db)
    assert response["run_id"]==run._id and response["predictions"]==[1.0,5.0]
    assert response["drift_recorded"] is False
    db.rollback.assert_awaited_once()


@pytest.mark.asyncio
async def test_prediction_reports_successful_telemetry():
    run=ExpiringRun()
    db=AsyncMock()
    db.get.return_value=run
    result=await predict_from_training_run(run.id,InferenceRequest(values=[0]),user=None,db=db)
    assert result["drift_recorded"] is True
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_legacy_nonobject_artifact_metadata_rejected():
    from fastapi import HTTPException
    run=ExpiringRun()
    run.hyperparameters=["legacy"]
    db=AsyncMock()
    db.get.return_value=run
    with pytest.raises(HTTPException) as exc:
        await predict_from_training_run(run.id,InferenceRequest(values=[0]),user=None,db=db)
    assert exc.value.status_code==404
    db.execute.assert_not_awaited()
