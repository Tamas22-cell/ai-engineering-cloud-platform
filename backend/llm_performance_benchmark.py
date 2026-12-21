
import json
import time
import statistics
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

API_URL = "http://127.0.0.1:8000/v1/completions"
MODEL = "Qwen/Qwen2.5-0.5B-Instruct"
CONCURRENCY_LEVELS = [1, 2, 4, 8]
REQUESTS_PER_LEVEL = 16


def percentile(values, p):
    if not values:
        return None

    values = sorted(values)
    index = (len(values) - 1) * p / 100
    lower = int(index)
    upper = min(lower + 1, len(values) - 1)

    return values[lower] + (
        values[upper] - values[lower]
    ) * (index - lower)


def run_request():
    payload = {
        "model": MODEL,
        "prompt": "Explain artificial intelligence in detail.",
        "max_tokens": 128,
        "temperature": 0.0,
        "stream": True,
        "stream_options": {"include_usage": True},
    }

    request = urllib.request.Request(
        API_URL,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )

    start = time.perf_counter()
    first_token = None
    tokens = None
    completed = False

    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            for line in response:
                line = line.decode().strip()

                if not line.startswith("data:"):
                    continue

                data = line[5:].strip()

                if data == "[DONE]":
                    completed = True
                    break

                chunk = json.loads(data)
                if not isinstance(chunk, dict) or chunk.get("error"):
                    raise RuntimeError("Invalid streaming response")

                if chunk.get("usage") is not None:
                    tokens = chunk["usage"]["completion_tokens"]

                for choice in chunk.get("choices", []):
                    if choice.get("text") and first_token is None:
                        first_token = time.perf_counter()

        elapsed = time.perf_counter() - start

        if not completed or first_token is None:
            raise RuntimeError("Incomplete streaming metrics")
        if type(tokens) is not int or tokens <= 0 or elapsed <= 0:
            raise RuntimeError("Invalid streaming token or timing metrics")

        return {
            "success": True,
            "latency": elapsed,
            "ttft_ms": (first_token - start) * 1000,
            "tokens": tokens,
            "tokens_per_second": tokens / elapsed,
        }

    except Exception as exc:
        # Do not persist raw server payloads or exception details in reports.
        return {"success": False, "error": type(exc).__name__}


def benchmark(concurrency):
    start = time.perf_counter()

    with ThreadPoolExecutor(max_workers=concurrency) as executor:
        results = list(
            executor.map(
                lambda _: run_request(),
                range(REQUESTS_PER_LEVEL),
            )
        )

    duration = time.perf_counter() - start
    successful = [r for r in results if r["success"]]
    failed = [r for r in results if not r["success"]]
    latencies = [r["latency"] for r in successful]

    return {
        "concurrency": concurrency,
        "requests": len(results),
        "successful": len(successful),
        "failed": len(failed),
        "error_rate_percent": len(failed) / len(results) * 100,
        "latency_p50": percentile(latencies, 50),
        "latency_p95": percentile(latencies, 95),
        "latency_p99": percentile(latencies, 99),
        "average_ttft_ms": (
            statistics.mean(r["ttft_ms"] for r in successful)
            if successful else None
        ),
        "throughput_tokens_per_second": (
            sum(r["tokens"] for r in successful) / duration
        ),
        "duration_seconds": duration,
        "errors": [r["error"] for r in failed],
    }


def main():
    print("LLM Performance Benchmark")
    print("Warming up model...")

    warmup = run_request()

    if not warmup["success"]:
        raise RuntimeError(warmup["error"])

    results = []

    for concurrency in CONCURRENCY_LEVELS:
        print(f"\nConcurrency: {concurrency}", flush=True)

        result = benchmark(concurrency)
        results.append(result)

        print(json.dumps(result, indent=2))

    report = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "model": MODEL,
        "engine": "vLLM",
        "results": results,
    }

    output = Path(__file__).resolve().parent
    output = output / "llm_benchmark_report.json"

    baseline = output.with_name("llm_benchmark_previous.json")

    if output.exists():
        baseline.write_bytes(output.read_bytes())

    output.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    print(f"\nReport saved: {output}")



    if baseline.exists():
        from agents.performance_drift import compare_performance

        try:
            drift = compare_performance(baseline, output)

            drift_path = output.with_name("performance_drift_report.json")
            drift_path.write_text(
                json.dumps(drift, indent=2),
                encoding="utf-8",
            )

            print(f"Performance Drift: {drift['status']}")
            print(f"Drift report saved: {drift_path}")

        except ValueError as exc:
            print(f"Drift comparison skipped: {exc}")

if __name__ == "__main__":
    main()
