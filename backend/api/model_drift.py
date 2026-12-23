from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from core.dependencies import get_current_user
from core.rate_limit import rate_limit
from agents.model_drift import DriftValidationError, ModelMetrics
from agents.model_drift_store import (
    save_drift_report,
    get_drift_history,
)

router = APIRouter(
    prefix="/model-drift",
    tags=["Model Drift Detection"],
)


class MetricsInput(BaseModel):
    faithfulness: float = Field(ge=0, le=1, strict=True, allow_inf_nan=False)
    answer_relevancy: float = Field(ge=0, le=1, strict=True, allow_inf_nan=False)
    hallucination_rate: float = Field(ge=0, le=1, strict=True, allow_inf_nan=False)
    latency_ms: float = Field(gt=0, strict=True, allow_inf_nan=False)
    throughput: float = Field(gt=0, strict=True, allow_inf_nan=False)


class DriftRequest(BaseModel):
    model_config = {'protected_namespaces': ('model_validate', 'model_dump')}
    model_name: str = Field(min_length=1, max_length=200)
    baseline: MetricsInput
    current: MetricsInput


@router.post(
    "/detect",
    dependencies=[Depends(rate_limit(10))],
)
async def detect_drift(
    data: DriftRequest,
    user=Depends(get_current_user),
):
    try:
        return await save_drift_report(
            user_id=str(user.id),
            model_name=data.model_name,
            baseline=ModelMetrics(**data.baseline.model_dump()),
            current=ModelMetrics(**data.current.model_dump()),
        )
    except DriftValidationError:
        raise HTTPException(status_code=422, detail="Invalid or unrepresentable drift measurements") from None


@router.get("/history")
async def history(
    model_name: str = Query(min_length=1, max_length=200),
    limit: int = Query(default=50, ge=1, le=200),
    user=Depends(get_current_user),
):
    return await get_drift_history(
        user_id=str(user.id),
        model_name=model_name,
        limit=limit,
    )
