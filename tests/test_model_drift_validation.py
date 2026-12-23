import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from agents.model_drift import (
    DriftStatus, DriftThresholds, DriftValidationError, ModelDriftDetector, ModelMetrics,
)
from api import model_drift


def metrics(**patch):
    values = dict(faithfulness=.9, answer_relevancy=.9,
                  hallucination_rate=.05, latency_ms=100, throughput=20)
    values.update(patch)
    return values


@pytest.mark.parametrize("value", [True, False, "0.9", None, float("nan"), float("inf"), 10**400])
def test_invalid_metric_types(value):
    with pytest.raises(DriftValidationError):
        ModelMetrics(**metrics(faithfulness=value))


@pytest.mark.parametrize("value", [True, "0.1", 0, -1, float("inf"), 10**400, 1e308])
def test_invalid_thresholds(value):
    with pytest.raises(DriftValidationError):
        DriftThresholds(faithfulness=value)


@pytest.mark.parametrize("value", [True, "0.9", float("nan"), float("inf")])
def test_api_rejects_coerced_or_nonfinite_metrics(value):
    with pytest.raises(ValidationError):
        model_drift.MetricsInput(**metrics(faithfulness=value))


def test_drift_threshold_boundary_and_finite_json():
    detector = ModelDriftDetector()
    result = detector.detect(ModelMetrics(**metrics()),
                             ModelMetrics(**metrics(latency_ms=125, throughput=12)))
    assert result["status"] == "CRITICAL"
    rows = {r["metric"]: r for r in result["metrics"]}
    assert rows["latency_ms"]["status"] == "WARNING"
    assert rows["throughput"]["status"] == "CRITICAL"
    assert result["drift_score"] == 100
    json.dumps(result, allow_nan=False)


def test_tiny_threshold_does_not_flag_zero_degradation():
    assert ModelDriftDetector.classify(0, 1e-15) == DriftStatus.STABLE


def test_unrepresentable_latency_ratio_rejected():
    with pytest.raises(DriftValidationError):
        ModelDriftDetector().detect(ModelMetrics(**metrics(latency_ms=1e-300)),
                                    ModelMetrics(**metrics(latency_ms=1e300)))


def test_unrepresentable_latency_percent_rejected():
    with pytest.raises(DriftValidationError):
        ModelDriftDetector().detect(ModelMetrics(**metrics(latency_ms=1)),
                                    ModelMetrics(**metrics(latency_ms=1e307)))


def test_invalid_drift_is_rejected_before_store(monkeypatch):
    from agents import model_drift_store

    init = AsyncMock()
    monkeypatch.setattr(model_drift_store, "initialize_store", init)
    request = model_drift.DriftRequest(model_name="fixture",
        baseline=metrics(latency_ms=1e-300), current=metrics(latency_ms=1e300))
    with pytest.raises(HTTPException) as exc:
        asyncio.run(model_drift.detect_drift(request, SimpleNamespace(id="fixture")))
    assert exc.value.status_code == 422
    init.assert_not_awaited()


def test_api_does_not_mask_storage_errors(monkeypatch):
    monkeypatch.setattr(model_drift, "save_drift_report", AsyncMock(side_effect=RuntimeError("storage unavailable")))
    request = model_drift.DriftRequest(model_name="fixture", baseline=metrics(), current=metrics())
    with pytest.raises(RuntimeError, match="storage unavailable"):
        asyncio.run(model_drift.detect_drift(request, SimpleNamespace(id="fixture")))
