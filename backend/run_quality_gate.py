"""Offline benchmark evidence gate; never authorizes or deploys a production model."""
import argparse
import json
import math
import tempfile
from pathlib import Path

from core.ai_quality_gate import evaluate_quality_gate
from core.ai_regression import compare_quality
from core.quality_evidence import validate_report_pair

DATASET_PATH = Path(__file__).parent / "rag" / "evaluation_dataset.json"


def read_report(path):
    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate JSON key")
            result[key] = value
        return result

    def reject_constant(_value):
        raise ValueError("Nonfinite JSON constant")

    report = json.loads(path.read_text(encoding="utf-8-sig"),
                        object_pairs_hook=unique_object, parse_constant=reject_constant)
    if not isinstance(report, dict):
        raise ValueError("Benchmark report must be an object")
    return report


def invalid_report():
    return {
        "schema_version": 2, "passed": False, "status": "INVALID_EVIDENCE",
        "production_promotion_authorized": False, "provider_attested": False,
        "release_review_ready": False, "evidence_consistent": False,
        "benchmark_review_ready": False,
    }


def write_report(output, report):
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        # Unique sibling avoids a predictable .partial path or concurrent-writer collision.
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=output.parent,
                                         prefix=".quality-gate-", suffix=".tmp",
                                         delete=False) as handle:
            temporary = Path(handle.name)
            json.dump(report, handle, indent=2, allow_nan=False)
            handle.write("\n")
        temporary.replace(output)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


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
    report = invalid_report()
    try:
        if not math.isfinite(args.max_drop) or not 0 <= args.max_drop <= 1:
            raise ValueError("Invalid regression threshold")
        retrieval = read_report(args.retrieval)
        ragas = read_report(args.ragas)
        candidate = validate_report_pair(retrieval, ragas, args.input, DATASET_PATH)
        report.update(evaluate_quality_gate(candidate["metrics"]))
        report["benchmark"] = candidate
        report["evidence_consistent"] = True
        report["regression"] = {"status": "NOT_EVALUATED"}
        if args.baseline:
            baseline = read_report(args.baseline)
            if baseline.get("schema_version") != 2 or baseline.get("evidence_consistent") is not True:
                raise ValueError("Baseline requires v2 consistent evidence")
            if not isinstance(baseline.get("benchmark"), dict) or not isinstance(baseline["benchmark"].get("metrics"), dict):
                raise ValueError("Invalid baseline benchmark")
            for key in ("embedding_provider", "judge_provider", "judge_engine_version", "query_count"):
                if not candidate[key] or baseline["benchmark"].get(key) != candidate[key]:
                    raise ValueError("Incompatible benchmark evaluator")
            regression = compare_quality(baseline["benchmark"], candidate, max_drop=args.max_drop)
            report["regression"] = regression
            report["passed"] = report["passed"] and regression["passed"]
            report["status"] = "PASS" if report["passed"] else "FAIL"
        report["benchmark_review_ready"] = bool(report["passed"] and report["regression"].get("passed") is True)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError, RecursionError):
        # Discard partial success state, not just its top-level PASS flag.
        report = invalid_report()
    write_report(args.output, report)
    print(json.dumps(report, indent=2, allow_nan=False))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
