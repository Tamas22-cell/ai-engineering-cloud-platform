"""Pure MLOps metrics summary and threshold evaluation helpers."""
from math import isfinite
from statistics import mean


def finite_number(value):
    try:
        return type(value) in (int, float) and isfinite(value)
    except OverflowError:
        return False


def summarize_metrics(values: list[float], threshold: float | None = None, direction: str = "below") -> dict:
    if not values or any(not finite_number(v) for v in values):
        raise ValueError("At least one finite numeric metric is required")
    if direction not in ("below", "above"):
        raise ValueError("Invalid threshold direction")
    if threshold is not None and not finite_number(threshold):
        raise ValueError("Threshold must be finite")
    values = [float(v) for v in values]
    latest = values[-1]
    average = mean(values)
    delta = latest - values[0]
    if not isfinite(average) or not isfinite(delta):
        raise ValueError("Unrepresentable metric summary")
    alert = threshold is not None and (
        (direction == "below" and latest < threshold)
        or (direction == "above" and latest > threshold)
    )
    return {
        "count": len(values),
        "latest": latest,
        "average": average,
        "minimum": min(values),
        "maximum": max(values),
        "delta": delta,
        "threshold": threshold,
        "direction": direction,
        "alert": alert,
    }
