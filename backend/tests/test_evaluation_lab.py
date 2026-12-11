"""Unit tests for dataset-aware Evaluation Lab comparison."""
from evaluation_lab import EvaluationRun, compare_regression_runs


def test_ranks_same_dataset_by_mae():
    result = compare_regression_runs([
        EvaluationRun("slow", "dataset-v1", {"mae": 0.3, "rmse": 0.4, "r2": 0.8}),
        EvaluationRun("fast", "dataset-v1", {"mae": 0.1, "rmse": 0.2, "r2": 0.9}),
    ])
    assert result["comparable"] is True
    assert [row["run_id"] for row in result["ranking"]] == ["fast", "slow"]
    assert [row["rank"] for row in result["ranking"]] == [1, 2]


def test_rejects_different_datasets():
    result = compare_regression_runs([
        EvaluationRun("a", "dataset-v1", {"mae": 0.1}),
        EvaluationRun("b", "dataset-v2", {"mae": 0.2}),
    ])
    assert result["comparable"] is False
    assert result["ranking"] == []


def test_rejects_unknown_dataset():
    result = compare_regression_runs([EvaluationRun("a", None, {"mae": 0.1})])
    assert result["comparable"] is False


def test_ignores_invalid_mae():
    result = compare_regression_runs([
        EvaluationRun("good", "dataset-v1", {"mae": 0.2}),
        EvaluationRun("bad", "dataset-v1", {"mae": float("nan")}),
    ])
    assert [row["run_id"] for row in result["ranking"]] == ["good"]
    assert result["excluded"][0]["run_id"] == "bad"


def test_deterministic_tiebreak():
    runs = [
        EvaluationRun("z", "dataset-v1", {"mae": 0.2}),
        EvaluationRun("a", "dataset-v1", {"mae": 0.2}),
    ]
    assert [row["run_id"] for row in compare_regression_runs(runs)["ranking"]] == ["a", "z"]
