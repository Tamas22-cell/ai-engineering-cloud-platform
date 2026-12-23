"""Registry input, metric summary and artifact boundary regression cases."""
import json

import pytest
from pydantic import ValidationError

from api.model_registry import ModelCreate, RunCreate
from core.artifact_integrity import artifact_integrity
from mlops.metrics import summarize_metrics


@pytest.mark.parametrize("field", ["name", "version", "framework"])
@pytest.mark.parametrize("value", ["  ", "bad\x00label"])
def test_invalid_registry_labels(field, value):
    data = {"name": "model", "version": "v1", "framework": "numpy"}
    data[field] = value
    with pytest.raises(ValidationError):
        ModelCreate(**data)


@pytest.mark.parametrize("field,value", [
    ("metric_name", " "), ("metric_name", "a\x00b"),
    ("metric_value", True), ("metric_value", "0.5"),
    ("metric_value", float("nan")), ("metric_value", float("inf")),
    ("duration_ms", True), ("duration_ms", "1"),
    ("duration_ms", 2147483648), ("duration_ms", -1),
])
def test_invalid_registry_run_inputs(field, value):
    data = {"metric_name": "loss", "metric_value": 0.5, "duration_ms": 1}
    data[field] = value
    with pytest.raises(ValidationError):
        RunCreate(**data)


def test_registry_integer_boundary():
    result = RunCreate(metric_name="count", metric_value=1, duration_ms=2147483647)
    assert result.duration_ms == 2147483647
    assert result.metric_value == 1.0


@pytest.mark.parametrize("value", [True, "0.5", None, 10**400])
def test_invalid_summary_values(value):
    with pytest.raises(ValueError):
        summarize_metrics([value])


@pytest.mark.parametrize("threshold", [True, "0.5", 10**400])
def test_invalid_summary_threshold(threshold):
    with pytest.raises(ValueError):
        summarize_metrics([0.5], threshold=threshold)


def test_unrepresentable_summary_delta():
    with pytest.raises(ValueError, match="Unrepresentable"):
        summarize_metrics([-1e308, 1e308])


def test_large_finite_mean_and_delta_serialize():
    result = summarize_metrics([1e308, 1e308], threshold=0)
    assert result["average"] == 1e308
    assert result["delta"] == 0
    json.dumps(result, allow_nan=False)


def test_excessively_nested_artifact_is_invalid():
    nested = {}
    root = nested
    for _ in range(2000):
        nested["child"] = {}
        nested = nested["child"]
    assert artifact_integrity(root, "a" * 64) is False
