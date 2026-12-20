import argparse
import json
from pathlib import Path

from core.ai_quality_gate import evaluate_quality_gate
from core.ai_regression import compare_quality


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--retrieval", type=Path, required=True)
    parser.add_argument("--ragas", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)

    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--max-drop", type=float, default=0.05)
    args = parser.parse_args()

    retrieval = json.loads(
        args.retrieval.read_text(encoding="utf-8-sig")
    )

    ragas = json.loads(
        args.ragas.read_text(encoding="utf-8-sig")
    )

    metrics = {
        "recall_at_k": retrieval["recall_at_k"],
        "mrr_at_k": retrieval["mrr_at_k"],
        "faithfulness": ragas["metrics"]["faithfulness"],
        "context_precision": ragas["metrics"]["context_precision"],
        "context_recall": ragas["metrics"]["context_recall"],
    }

    dataset_hash = retrieval.get("dataset_hash")

    if not dataset_hash or dataset_hash != ragas.get("dataset_hash"):
        raise ValueError("Benchmark dataset mismatch")

    candidate = {
        "dataset_hash": dataset_hash,
        "embedding_model": retrieval["embedding_model"],
        "judge_model": ragas["judge_model"],
        "top_k": retrieval["top_k"],
        "metrics": metrics,
    }

    report = evaluate_quality_gate(metrics)
    report["benchmark"] = candidate

    if args.baseline:
        baseline = json.loads(
            args.baseline.read_text(encoding="utf-8-sig")
        )

        regression = compare_quality(
            baseline["benchmark"],
            candidate,
            max_drop=args.max_drop,
        )

        report["regression"] = regression
        report["passed"] = report["passed"] and regression["passed"]
        report["status"] = "PASS" if report["passed"] else "FAIL"
    else:
        report["regression"] = {"status": "NOT_EVALUATED"}

    args.output.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    args.output.write_text(
        json.dumps(report, indent=2, allow_nan=False),
        encoding="utf-8",
    )

    print(json.dumps(report, indent=2))

    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
