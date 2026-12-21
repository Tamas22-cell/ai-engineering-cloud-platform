from pydantic import ValidationError
import pytest

from api.model_registry import ModelCreate, StageUpdate


def test_valid_model():
    model = ModelCreate(name="classifier", version="v1", framework="pytorch")
    assert model.name == "classifier"


def test_model_name_is_required():
    with pytest.raises(ValidationError):
        ModelCreate(name="", version="v1", framework="pytorch")


def test_stage_rejects_invalid_values():
    with pytest.raises(ValidationError):
        StageUpdate(stage="unreviewed")


def test_production_stage_is_valid():
    assert StageUpdate(stage="production").stage == "production"


from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from fastapi import HTTPException
from api.model_registry import update_stage


@pytest.mark.asyncio
@pytest.mark.parametrize("target", ["staging", "production"])
async def test_direct_stage_cannot_bypass_promotion_gate(target):
    model = SimpleNamespace(id="fixture", stage="development")
    db = AsyncMock()
    db.execute.return_value = Mock(scalar_one_or_none=Mock(return_value=model))
    db.add = Mock()
    with pytest.raises(HTTPException) as exc:
        await update_stage(model.id, StageUpdate(stage=target), user=SimpleNamespace(id="admin"), db=db)
    assert exc.value.status_code == 409
    assert model.stage == "development"
    db.commit.assert_not_awaited()
    db.add.assert_not_called()


@pytest.mark.asyncio
async def test_archive_transition_is_audited():
    model = SimpleNamespace(id="fixture", stage="staging")
    db = AsyncMock()
    db.execute.return_value = Mock(scalar_one_or_none=Mock(return_value=model))
    db.add = Mock()
    result = await update_stage(model.id, StageUpdate(stage="archived"), user=SimpleNamespace(id="admin"), db=db)
    assert result.stage == "archived"
    assert db.add.call_args.args[0].event_type == "mlops.stage.staging.archived:fixture"
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_existing_stage_noop_does_not_mutate():
    model = SimpleNamespace(id="fixture", stage="production")
    db = AsyncMock()
    db.execute.return_value = Mock(scalar_one_or_none=Mock(return_value=model))
    result = await update_stage(model.id, StageUpdate(stage="production"), user=SimpleNamespace(id="admin"), db=db)
    assert result.stage == "production"
    db.commit.assert_not_awaited()
