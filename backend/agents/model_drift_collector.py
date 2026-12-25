"""Read comparable, complete performance benchmark evidence without inference."""
import json
from datetime import datetime
from math import isfinite
from pathlib import Path

from core.benchmark_provenance import strict_json


def positive_number(value):
    try:
        return type(value) in (int, float) and isfinite(value) and value > 0
    except OverflowError:
        return False


def parse_timestamp(value):
    if not isinstance(value, str):
        raise ValueError("Invalid benchmark timestamp")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.utcoffset() is None:
        raise ValueError("Benchmark timestamp must include timezone")
    return parsed


def collect_performance(path, concurrency=8):
    if type(concurrency) is not int or concurrency < 1:
        raise ValueError("Invalid concurrency")
    report = strict_json(Path(path).read_bytes())
    if not isinstance(report, dict) or any(
        not isinstance(report.get(k), str) or not report[k].strip()
        for k in ("model", "engine", "timestamp")
    ):
        raise ValueError("Invalid benchmark metadata")
    parse_timestamp(report["timestamp"])
    rows = report.get("results")
    if not isinstance(rows, list) or not 1 <= len(rows) <= 100:
        raise ValueError("Invalid benchmark rows")
    by_concurrency = {}
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Invalid benchmark row")
        level = row.get("concurrency")
        if type(level) is not int or level < 1 or level in by_concurrency:
            raise ValueError("Invalid or duplicate concurrency")
        counts = [row.get(k) for k in ("requests", "successful", "failed")]
        if any(type(n) is not int or n < 0 for n in counts):
            raise ValueError("Invalid request counts")
        requests, successful, failed = counts
        if requests < 1 or successful + failed != requests:
            raise ValueError("Inconsistent request counts")
        by_concurrency[level] = row
    if concurrency not in by_concurrency:
        raise ValueError("Concurrency not found")
    row = by_concurrency[concurrency]
    if row["failed"] != 0:
        raise ValueError("Comparison requires complete successful measurements")
    rate = row.get("error_rate_percent")
    if type(rate) not in (int, float) or rate != 0:
        raise ValueError("Inconsistent error rate")
    latency = row.get("latency_p95")
    throughput = row.get("throughput_tokens_per_second")
    if not positive_number(latency) or not positive_number(throughput):
        raise ValueError("Invalid performance metrics")
    # Optional detailed measurements in the current benchmark format must not
    # contradict the selected successful measurement. Legacy minimal reports
    # remain readable, but provided evidence cannot be silently ignored.
    for field in ("latency_p50", "latency_p99", "average_ttft_ms", "duration_seconds"):
        if field in row and not positive_number(row[field]):
            raise ValueError(f"Invalid performance metric: {field}")
    if ("latency_p50" in row and row["latency_p50"] > latency
            or "latency_p99" in row and row["latency_p99"] < latency):
        raise ValueError("Inconsistent latency percentiles")
    if "errors" in row and (not isinstance(row["errors"], list) or row["errors"]):
        raise ValueError("Successful measurement contains errors")
    latency_ms = latency * 1000.0
    if not positive_number(latency_ms):
        raise ValueError("Invalid latency conversion")
    return {
        "model": report["model"],
        "engine": report["engine"],
        "timestamp": report["timestamp"],
        "concurrency": concurrency,
        "requests": row["requests"],
        "latency_ms": latency_ms,
        "throughput": throughput,
        "error_rate_percent": rate,
        "source": "vLLM Benchmark",
    }


if __name__ == "__main__":
    path = Path(__file__).resolve().parents[1] / "llm_benchmark_report.json"
    print(json.dumps(collect_performance(path), indent=2, allow_nan=False))
