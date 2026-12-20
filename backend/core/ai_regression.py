import math


def compare_quality(
    baseline: dict,
    candidate: dict,
    max_drop: float = 0.05,
) -> dict:

    if (not isinstance(max_drop, (int, float)) or isinstance(max_drop, bool)
            or not math.isfinite(max_drop) or not 0 <= max_drop <= 1):
        raise ValueError("Invalid regression threshold")

    required_metadata = (
        "dataset_hash",
        "embedding_model",
        "judge_model",
        "top_k",
    )

    for field in required_metadata:
        old = baseline.get(field)
        new = candidate.get(field)

        if old is None or new is None or old != new:
            raise ValueError(f"Incompatible benchmark: {field}")

    metrics = (
        "recall_at_k",
        "mrr_at_k",
        "faithfulness",
        "context_precision",
        "context_recall",
    )

    results = []

    for metric in metrics:
        old = baseline["metrics"].get(metric)
        new = candidate["metrics"].get(metric)

        for value in (old, new):
            if (
                not isinstance(value, (int, float))
                or isinstance(value, bool)
                or not math.isfinite(value)
                or not 0 <= value <= 1
            ):
                raise ValueError(f"Invalid metric: {metric}")

        drop = max(0.0, old - new)

        results.append({
            "metric": metric,
            "baseline": old,
            "candidate": new,
            "degradation": round(drop, 6),
            "passed": drop <= max_drop + 1e-12,
        })

    passed = all(row["passed"] for row in results)

    return {
        "passed": passed,
        "status": "PASS" if passed else "REGRESSION",
        "max_allowed_drop": max_drop,
        "results": results,
    }
