import json

import pytest

from agents.model_drift_collector import collect_performance
from agents.performance_drift import compare_performance


def report(**patch):
    row = {
        "concurrency": 8, "requests": 16, "successful": 16, "failed": 0,
        "error_rate_percent": 0, "latency_p95": 4,
        "throughput_tokens_per_second": 20,
    }
    row.update(patch)
    return {
        "model": "fixture", "engine": "vLLM",
        "timestamp": "2026-12-22T00:00:00Z", "results": [row],
    }


def save(path, data):
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_comparable_performance_thresholds(tmp_path):
    base = save(tmp_path / "base.json", report())
    current = report(latency_p95=5, throughput_tokens_per_second=12)
    current["timestamp"] = "2026-12-23T00:00:00Z"
    result = compare_performance(base, save(tmp_path / "new.json", current))
    assert result["status"] == "CRITICAL"
    assert result["metrics"][0]["baseline"] == 4000
    assert result["metrics"][0]["status"] == "WARNING"
    assert result["metrics"][1]["status"] == "CRITICAL"


@pytest.mark.parametrize("patch", [
    {"successful": 15, "failed": 1, "error_rate_percent": 6.25},
    {"successful": 15}, {"requests": True},
    {"requests": 0, "successful": 0},
    {"error_rate_percent": 1}, {"error_rate_percent": False},
    {"latency_p95": "4"}, {"latency_p95": True},
    {"latency_p95": 1e308}, {"latency_p95": None},
    {"throughput_tokens_per_second": 0},
    {"throughput_tokens_per_second": float("inf")},
    {"throughput_tokens_per_second": 10**400},
])
def test_invalid_measurements_rejected(tmp_path, patch):
    with pytest.raises(ValueError):
        collect_performance(save(tmp_path / "report.json", report(**patch)))


@pytest.mark.parametrize("defect", ["duplicate", "missing", "timestamp", "no_timezone", "model", "json_key"])
def test_invalid_report_metadata(tmp_path, defect):
    data = report()
    if defect == "duplicate":
        data["results"] *= 2
    elif defect == "missing":
        data["results"] = []
    elif defect == "timestamp":
        data["timestamp"] = "unknown"
    elif defect == "no_timezone":
        data["timestamp"] = "2026-12-22T00:00:00"
    elif defect == "model":
        data["model"] = " "
    path = save(tmp_path / "report.json", data)
    if defect == "json_key":
        path.write_text(json.dumps(data)[:-1] + ', "model": "another"}', encoding="utf-8")
    with pytest.raises(ValueError):
        collect_performance(path)


@pytest.mark.parametrize("defect", ["same", "older", "model", "engine", "requests", "overflow"])
def test_incompatible_performance_reports(tmp_path, defect):
    baseline, current = report(), report()
    current["timestamp"] = "2026-12-23T00:00:00Z"
    if defect == "same":
        current["timestamp"] = "2026-12-22T01:00:00+01:00"
    elif defect == "older":
        current["timestamp"] = "2026-12-21T00:00:00Z"
    elif defect == "model":
        current["model"] = "other"
    elif defect == "engine":
        current["engine"] = "other"
    elif defect == "requests":
        current["results"][0].update(requests=8, successful=8)
    elif defect == "overflow":
        baseline["results"][0]["latency_p95"] = 1e-300
        current["results"][0]["latency_p95"] = 1e300
    with pytest.raises(ValueError):
        compare_performance(save(tmp_path / "base.json", baseline),
                            save(tmp_path / "current.json", current))


@pytest.mark.parametrize("patch", [
    {"latency_p50": 5}, {"latency_p99": 3},
    {"latency_p50": True}, {"latency_p99": float("inf")},
    {"average_ttft_ms": -1}, {"duration_seconds": 0},
    {"errors": ["unexpected error"]}, {"errors": "invalid"},
])
def test_contradictory_detailed_measurements_rejected(tmp_path, patch):
    with pytest.raises(ValueError):
        collect_performance(save(tmp_path / "report.json", report(**patch)))


def test_valid_detailed_measurements_are_backward_compatible(tmp_path):
    data = report(latency_p50=3, latency_p99=5, average_ttft_ms=80,
                  duration_seconds=10, errors=[])
    result = collect_performance(save(tmp_path / "report.json", data))
    assert result["latency_ms"] == 4000
    assert result["throughput"] == 20
