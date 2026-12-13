
import json
import unittest
from pathlib import Path
from unittest.mock import patch

import llm_performance_benchmark as engine


class TestLLMBenchmark(unittest.TestCase):

    def test_percentile_p50(self):
        self.assertEqual(engine.percentile([1, 2, 3, 4, 5], 50), 3)

    def test_percentile_p95(self):
        self.assertAlmostEqual(
            engine.percentile([1, 2, 3, 4, 5], 95), 4.8
        )

    def test_empty_percentile(self):
        self.assertIsNone(engine.percentile([], 95))

    def test_single_value(self):
        self.assertEqual(engine.percentile([5], 99), 5)

    def test_concurrency_levels(self):
        self.assertEqual(engine.CONCURRENCY_LEVELS, [1, 2, 4, 8])

    @patch.object(engine, "run_request")
    def test_successful_benchmark(self, mock):
        mock.return_value = {
            "success": True,
            "latency": 1.0,
            "ttft_ms": 100.0,
            "tokens": 128,
        }

        result = engine.benchmark(2)

        self.assertEqual(result["successful"], 16)
        self.assertEqual(result["failed"], 0)
        self.assertEqual(result["error_rate_percent"], 0)
        self.assertGreater(result["throughput_tokens_per_second"], 0)

    @patch.object(engine, "run_request")
    def test_failed_benchmark(self, mock):
        mock.return_value = {
            "success": False,
            "error": "API unavailable",
        }

        result = engine.benchmark(2)

        self.assertEqual(result["failed"], 16)
        self.assertEqual(result["error_rate_percent"], 100)
        self.assertIsNone(result["latency_p95"])

    def test_report_structure(self):
        path = Path(__file__).parent / "llm_benchmark_report.json"
        report = json.loads(path.read_text(encoding="utf-8"))

        self.assertEqual(report["engine"], "vLLM")
        self.assertEqual(len(report["results"]), 4)
        self.assertEqual(
            sum(r["requests"] for r in report["results"]), 64
        )


if __name__ == "__main__":
    unittest.main()
