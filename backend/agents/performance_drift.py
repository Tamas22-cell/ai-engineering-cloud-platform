from math import isfinite
from agents.model_drift import ModelDriftDetector
from agents.model_drift_collector import collect_performance, parse_timestamp


def compare_performance(baseline_path, current_path, concurrency=8):

    baseline = collect_performance(
        baseline_path, concurrency
    )

    current = collect_performance(
        current_path, concurrency
    )

    for key in ("model", "engine", "concurrency", "requests"):
        if baseline[key] != current[key]:
            raise ValueError(f"Incompatible benchmark: {key}")

    if parse_timestamp(current['timestamp']) <= parse_timestamp(baseline['timestamp']):
        raise ValueError('Current report must be newer than baseline')

    detector = ModelDriftDetector()

    changes = {
        "latency_ms": detector.relative_increase(
            baseline["latency_ms"],
            current["latency_ms"],
        ),
        "throughput": detector.relative_drop(
            baseline["throughput"],
            current["throughput"],
        ),
    }

    metrics = []

    for name, value in changes.items():
        if not isfinite(value) or not isfinite(value * 100):
            raise ValueError('Nonfinite performance degradation')
        threshold = getattr(detector.thresholds, name)
        status = detector.classify(value, threshold)

        metrics.append({
            "metric": name,
            "baseline": baseline[name],
            "current": current[name],
            "degradation_percent": round(value * 100, 2),
            "status": status.value,
        })

    statuses = [m["status"] for m in metrics]

    overall = (
        "CRITICAL" if "CRITICAL" in statuses
        else "WARNING" if "WARNING" in statuses
        else "STABLE"
    )

    return {
        "model": current["model"],
        "timestamp": current["timestamp"],
        "status": overall,
        "baseline_timestamp": baseline["timestamp"],
        "metrics": metrics,
        "alerts": [
            m for m in metrics
            if m["status"] != "STABLE"
        ],
    }
