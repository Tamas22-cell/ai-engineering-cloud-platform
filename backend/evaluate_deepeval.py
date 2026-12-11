"""Evaluate public RAG benchmark rows with a local Ollama judge."""
import argparse
import json
import math
import os
from pathlib import Path
from importlib.metadata import version

def score_rows(rows, make_case, make_metrics):
    if not isinstance(rows, list) or not rows:
        raise ValueError("Expected nonempty benchmark array")
    results = []
    for row in rows:
        for key in ("user_input", "response", "reference"):
            if not isinstance(row.get(key), str) or not row[key].strip():
                raise ValueError(f"Invalid {key}")
        contexts = row.get("retrieved_contexts")
        if not isinstance(contexts, list) or not contexts or not all(isinstance(x, str) and x.strip() for x in contexts):
            raise ValueError("Invalid retrieval contexts")
        case = make_case(row)
        scores = {}
        reasons = {}
        for name, metric in make_metrics().items():
            metric.measure(case)
            value = float(metric.score)
            if not math.isfinite(value) or not 0 <= value <= 1:
                raise ValueError(f"Invalid score: {name}")
            scores[name] = value
            reasons[name] = str(metric.reason or "")
        results.append({"user_input": row["user_input"], "metrics": scores, "reasons": reasons})
    return {"sample_count": len(results), "metrics": {k: sum(row["metrics"][k] for row in results)/len(results) for k in results[0]["metrics"]}, "results": results}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--model", default="qwen2.5:7b")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    os.environ["DEEPEVAL_TELEMETRY_OPT_OUT"] = "YES"
    from deepeval.models import OllamaModel
    from deepeval.metrics import FaithfulnessMetric, AnswerRelevancyMetric, HallucinationMetric
    from deepeval.test_case import LLMTestCase
    judge = OllamaModel(model=args.model, base_url="http://127.0.0.1:11434", temperature=0)
    def make_case(row):
        return LLMTestCase(input=row["user_input"], actual_output=row["response"], retrieval_context=row["retrieved_contexts"], context=[row["reference"]])
    def make_metrics():
        return {"faithfulness": FaithfulnessMetric(model=judge, async_mode=False), "answer_relevancy": AnswerRelevancyMetric(model=judge, async_mode=False), "hallucination": HallucinationMetric(model=judge, async_mode=False)}
    report = score_rows(json.loads(args.input.read_text(encoding="utf-8")), make_case, make_metrics)
    report.update(engine="deepeval", engine_version=version("deepeval"), judge_model=args.model, judge_provider="ollama")
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")
    print(json.dumps(report["metrics"], indent=2))

if __name__ == "__main__":
    main()
