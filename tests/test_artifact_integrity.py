"""Offline regression artifact contracts and active catalog consistency."""
import hashlib
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import HTTPException

from api import training
from core.artifact_integrity import artifact_checks, artifact_integrity, model_parameters
from models.active_model_version import ActiveModelVersion
from models.ml_experiment import MLExperimentRun

EID = "00000000-0000-0000-0000-000000000001"
RID = "00000000-0000-0000-0000-000000000002"
OLD = "00000000-0000-0000-0000-000000000003"


def fixture(run_id=RID, **changes):
    artifact = {"schema_version":1,"algorithm":"numpy_gradient_descent","features":["x"],
                "target":"y","parameters":{"weight":2.0,"bias":1.0,"input_mean":0.0,"input_std":1.0}}
    artifact["parameters"].update(changes)
    digest = hashlib.sha256(json.dumps(artifact,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    return SimpleNamespace(id=run_id,experiment_id=EID,status="completed",
        hyperparameters={"model_artifact":artifact,"artifact_sha256":digest},
        dataset_version="v1",git_commit_sha=None,created_at=None)


@pytest.mark.parametrize("changes", [{"input_std":0},{"input_std":-1},{"weight":True},{"bias":"1"},{"weight":float("inf")}])
def test_even_matching_digest_does_not_make_invalid_model_eligible(changes):
    run=fixture(**changes)
    assert not all(artifact_checks(run).values())
    with pytest.raises(ValueError):
        model_parameters(run.hyperparameters["model_artifact"])


def test_integrity_rejects_malformed_digest_without_exception():
    a=fixture().hyperparameters["model_artifact"]
    for digest in (None,"ä"*64,"a"*63,"A"*64):
        assert not artifact_integrity(a,digest)


@pytest.mark.asyncio
async def test_catalog_reports_real_active_version_even_outside_recent_rows():
    recent,old=fixture(),fixture(OLD)
    db=AsyncMock()
    db.get.side_effect=[object(),SimpleNamespace(run_id=OLD),old]
    db.execute.return_value=Mock(scalars=Mock(return_value=[recent]))
    result=await training.list_artifact_versions(EID,user=None,db=db)
    assert result["active_version_id"]==OLD
    assert result["active_version_valid"] is True
    assert result["rollback_supported"] is True
    assert {v["run_id"]:v["active"] for v in result["versions"]}=={RID:False,OLD:True}


@pytest.mark.asyncio
async def test_catalog_distinguishes_invalid_active_pointer():
    db=AsyncMock()
    db.get.side_effect=[object(),SimpleNamespace(run_id=OLD),None]
    db.execute.return_value=Mock(scalars=Mock(return_value=[]))
    result=await training.list_artifact_versions(EID,user=None,db=db)
    assert result["active_version_id"]==OLD
    assert result["active_version_valid"] is False
    assert result["rollback_supported"] is False


@pytest.mark.asyncio
async def test_preview_activation_and_prediction_reject_same_invalid_artifact():
    run=fixture(input_std=0)
    db=AsyncMock()
    db.get.side_effect=[object(),run]
    preview=await training.rollback_preview(EID,RID,user=None,db=db)
    assert preview["checks"]["integrity_ok"] is True
    assert preview["checks"]["parameters_valid"] is False
    assert preview["eligible_for_activation_review"] is False
    db.get.side_effect=[run]
    db.execute.return_value=Mock(scalar_one_or_none=Mock(return_value=object()))
    db.add=Mock()
    with pytest.raises(HTTPException) as exc:
        await training.activate_model_version(EID,RID,user=SimpleNamespace(id="admin"),db=db)
    assert exc.value.status_code==409
    db.add.assert_not_called()
    db.commit.assert_not_awaited()
    db.get.side_effect=[run]
    with pytest.raises(HTTPException) as exc:
        await training.predict_from_training_run(RID,training.InferenceRequest(values=[1]),user=None,db=db)
    assert exc.value.status_code==422


@pytest.mark.asyncio
async def test_valid_activation_keeps_existing_pointer_contract():
    run=fixture()
    pointer=SimpleNamespace(run_id=OLD)
    db=AsyncMock()
    db.execute.return_value=Mock(scalar_one_or_none=Mock(return_value=object()))
    db.get.side_effect=[run,pointer]
    db.add=Mock()
    result=await training.activate_model_version(EID,RID,user=SimpleNamespace(id="admin"),db=db)
    assert pointer.run_id==RID
    assert result["previous_run_id"]==OLD
    assert result["artifact_deployed"] is False
    db.commit.assert_awaited_once()
