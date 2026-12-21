"""Offline benchmark evidence gate; never authorizes or deploys a production model."""
import argparse
import json
from pathlib import Path

from core.ai_quality_gate import evaluate_quality_gate
from core.ai_regression import compare_quality
from core.quality_evidence import validate_report_pair

DATASET_PATH = Path(__file__).parent / "rag" / "evaluation_dataset.json"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--retrieval", type=Path, required=True)
    parser.add_argument("--ragas", type=Path, required=True)
    parser.add_argument("--input", type=Path, required=True, help="Exact evaluated public RAGAS input")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--max-drop", type=float, default=0.05)
    args = parser.parse_args()
    protected = [args.retrieval, args.ragas, args.input, DATASET_PATH]
    if args.baseline:
        protected.append(args.baseline)
    if args.output.resolve() in {path.resolve() for path in protected}:
        parser.error("Output must not overwrite benchmark evidence")
    report = {
        "schema_version": 2, "passed": False, "status": "INVALID_EVIDENCE",
        "production_promotion_authorized": False, "provider_attested": False,
        "release_review_ready": False,
    }
    try:
        retrieval = json.loads(args.retrieval.read_text(encoding="utf-8-sig"))
        ragas = json.loads(args.ragas.read_text(encoding="utf-8-sig"))
        candidate = validate_report_pair(retrieval, ragas, args.input, DATASET_PATH)
        report.update(evaluate_quality_gate(candidate["metrics"]))
        report["benchmark"] = candidate
        report["evidence_consistent"] = True
        report["regression"] = {"status": "NOT_EVALUATED"}
        if args.baseline:
            baseline = json.loads(args.baseline.read_text(encoding="utf-8-sig"))
            if baseline.get("schema_version") != 2 or baseline.get("evidence_consistent") is not True:
                raise ValueError("Baseline requires v2 consistent evidence")
            for key in ("embedding_provider", "judge_provider", "judge_engine_version", "query_count"):
                if not candidate[key] or baseline["benchmark"].get(key) != candidate[key]:
                    raise ValueError("Incompatible benchmark evaluator")
            regression = compare_quality(baseline["benchmark"], candidate, max_drop=args.max_drop)
            report["regression"] = regression
            report["passed"] = report["passed"] and regression["passed"]
            report["status"] = "PASS" if report["passed"] else "FAIL"
        report["benchmark_review_ready"] = bool(report["passed"] and report["regression"].get("passed") is True)
    except (OSError, ValueError, TypeError, KeyError, OverflowError):
        # Replace any earlier passing report; do not expose raw file data.
        report.update(passed=False, status="INVALID_EVIDENCE", evidence_consistent=False,
                      benchmark_review_ready=False)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_name(args.output.name + ".partial")
    temporary.write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")
    temporary.replace(args.output)
    print(json.dumps(report, indent=2, allow_nan=False))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
