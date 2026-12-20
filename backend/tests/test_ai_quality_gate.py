import json
import pytest

from core.ai_quality_gate import evaluate_quality_gate
from core.ai_regression import compare_quality
from core.benchmark_provenance import validate_benchmark_input


METRICS = {
    "recall_at_k": 0.90,
    "mrr_at_k": 0.85,
    "faithfulness": 0.95,
    "context_precision": 0.90,
    "context_recall": 0.90,
}


def benchmark():
    return {
        "dataset_hash": "test-dataset",
        "embedding_model": "test-embedding",
        "judge_model": "test-judge",
        "top_k": 3,
        "metrics": dict(METRICS),
    }


def test_quality_gate_pass():
    assert evaluate_quality_gate(METRICS)["passed"]


def test_quality_gate_failure():
    metrics = dict(METRICS)
    metrics["faithfulness"] = 0.40
    assert not evaluate_quality_gate(metrics)["passed"]


@pytest.mark.parametrize("value", [None, float("nan"), float("inf"), True, -1, 2])
def test_invalid_metric(value):
    metrics = dict(METRICS)
    metrics["faithfulness"] = value
    assert not evaluate_quality_gate(metrics)["passed"]


def test_missing_metric():
    metrics = dict(METRICS)
    del metrics["faithfulness"]
    assert not evaluate_quality_gate(metrics)["passed"]


def test_regression_pass():
    assert compare_quality(benchmark(), benchmark())["passed"]


def test_regression_failure():
    baseline = benchmark()
    candidate = benchmark()
    candidate["metrics"]["faithfulness"] = 0.80
    assert not compare_quality(baseline, candidate)["passed"]


def test_dataset_mismatch():
    baseline = benchmark()
    candidate = benchmark()
    candidate["dataset_hash"] = "different-dataset"

    with pytest.raises(ValueError):
        compare_quality(baseline, candidate)


@pytest.fixture
def dataset_path(tmp_path):
    p = tmp_path / "dataset.json"
    p.write_text(json.dumps({
        "dataset": "test-v1",
        "passages": [{"id": "p1", "text": "Reference"}],
        "queries": [{
            "question": "Question?",
            "relevant_passage_ids": ["p1"],
        }],
    }), encoding="utf-8")
    return p


def test_provenance_pass(dataset_path):
    rows = [{
        "user_input": "Question?",
        "reference": "Reference",
        "retrieved_contexts": ["Reference"],
    }]

    result = validate_benchmark_input(rows, dataset_path)
    assert result["provenance_validated"]
    assert len(result["dataset_hash"]) == 64


def test_provenance_invalid_reference(dataset_path):
    rows = [{
        "user_input": "Question?",
        "reference": "Fake reference",
        "retrieved_contexts": ["Reference"],
    }]

    with pytest.raises(ValueError):
        validate_benchmark_input(rows, dataset_path)


def test_provenance_incomplete_dataset(dataset_path):
    with pytest.raises(ValueError):
        validate_benchmark_input([], dataset_path)


@pytest.mark.parametrize("threshold", [True, False, None, "0.5", float("nan"), float("inf"), -0.1, 1.1])
def test_invalid_quality_threshold_rejected(threshold):
    with pytest.raises(ValueError, match="Invalid threshold"):
        evaluate_quality_gate(METRICS, {"faithfulness": threshold})


@pytest.mark.parametrize("threshold", [True, False, None, "0.05", float("nan"), float("inf"), -0.1, 1.1])
def test_invalid_regression_threshold_rejected(threshold):
    with pytest.raises(ValueError, match="Invalid regression threshold"):
        compare_quality(benchmark(), benchmark(), max_drop=threshold)
