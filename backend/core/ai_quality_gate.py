import math


QUALITY_THRESHOLDS = {
    "recall_at_k": 0.80,
    "mrr_at_k": 0.70,
    "faithfulness": 0.85,
    "context_precision": 0.75,
    "context_recall": 0.80,
}


def evaluate_quality_gate(
    metrics: dict,
    thresholds: dict | None = None,
) -> dict:

    thresholds = (
        QUALITY_THRESHOLDS
        if thresholds is None
        else thresholds
    )

    if not thresholds:
        raise ValueError("Quality thresholds required")

    results = []

    for name, minimum in thresholds.items():
        if (not isinstance(minimum, (int, float)) or isinstance(minimum, bool)
                or not math.isfinite(minimum) or not 0 <= minimum <= 1):
            raise ValueError(f"Invalid threshold: {name}")

        value = metrics.get(name)

        valid = (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and math.isfinite(value)
            and 0 <= value <= 1
        )

        passed = valid and value >= minimum

        results.append({
            "metric": name,
            "value": value if valid else None,
            "threshold": minimum,
            "passed": passed,
        })

    passed = all(row["passed"] for row in results)

    return {
        "passed": passed,
        "status": "PASS" if passed else "FAIL",
        "metrics": results,
        "failed_metrics": [
            row["metric"]
            for row in results
            if not row["passed"]
        ],
    }
