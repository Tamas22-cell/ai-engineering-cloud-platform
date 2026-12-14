import json
from pathlib import Path
from math import isfinite


def collect_performance(path, concurrency=8):
    report = json.loads(
        Path(path).read_text(encoding="utf-8-sig")
    )

    row = next(
        (
            item for item in report["results"]
            if item["concurrency"] == concurrency
        ),
        None,
    )

    if row is None:
        raise ValueError("Concurrency not found")

    latency = float(row["latency_p95"]) * 1000
    throughput = float(row["throughput_tokens_per_second"])

    if not all(
        isfinite(v) and v > 0
        for v in (latency, throughput)
    ):
        raise ValueError("Invalid performance metrics")

    return {
        "model": report["model"],
        "engine": report["engine"],
        "timestamp": report["timestamp"],
        "concurrency": concurrency,
        "latency_ms": latency,
        "throughput": throughput,
        "error_rate_percent": row["error_rate_percent"],
        "source": "vLLM Benchmark",
    }


if __name__ == "__main__":
    path = (
        Path(__file__).resolve().parents[1]
        / "llm_benchmark_report.json"
    )

    print(json.dumps(
        collect_performance(path),
        indent=2,
    ))
