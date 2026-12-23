from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from enum import Enum
from math import isfinite


class DriftValidationError(ValueError):
    """Invalid or unrepresentable drift measurements."""


def finite_number(value):
    try:
        return type(value) in (int, float) and isfinite(value)
    except OverflowError:
        return False


class DriftStatus(str, Enum):
    STABLE = "STABLE"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


@dataclass(frozen=True)
class ModelMetrics:
    faithfulness: float
    answer_relevancy: float
    hallucination_rate: float
    latency_ms: float
    throughput: float

    def __post_init__(self):
        for name, value in asdict(self).items():
            if not finite_number(value):
                raise DriftValidationError(f"{name} must be a finite number")
            object.__setattr__(self, name, float(value))

        for name in (
            "faithfulness",
            "answer_relevancy",
            "hallucination_rate",
        ):
            if not 0 <= getattr(self, name) <= 1:
                raise DriftValidationError(f"{name} must be between 0 and 1")

        if self.latency_ms <= 0 or self.throughput <= 0:
            raise DriftValidationError(
                "Latency and throughput must be positive"
            )


@dataclass(frozen=True)
class DriftThresholds:
    faithfulness: float = 0.10
    answer_relevancy: float = 0.10
    hallucination_rate: float = 0.05
    latency_ms: float = 0.25
    throughput: float = 0.20

    def __post_init__(self):
        for name, value in asdict(self).items():
            if not finite_number(value) or value <= 0 or not isfinite(float(value) * 100):
                raise DriftValidationError(
                    f"Invalid threshold: {name}"
                )
            object.__setattr__(self, name, float(value))


@dataclass
class DriftResult:
    metric: str
    baseline: float
    current: float
    degradation: float
    threshold: float
    status: str
    unit: str


class ModelDriftDetector:

    def __init__(
        self,
        thresholds: DriftThresholds | None = None,
    ):
        self.thresholds = thresholds or DriftThresholds()

    @staticmethod
    def relative_drop(baseline, current):
        if baseline == 0:
            return 0.0

        return max(
            0.0,
            (baseline - current) / baseline,
        )

    @staticmethod
    def relative_increase(baseline, current):
        return max(
            0.0,
            (current - baseline) / baseline,
        )

    @staticmethod
    def classify(degradation, threshold):
        if not finite_number(degradation) or degradation < 0 or not finite_number(threshold) or threshold <= 0:
            raise DriftValidationError("Invalid degradation or threshold")
        ratio = degradation / threshold
        if not isfinite(ratio):
            raise DriftValidationError("Unrepresentable drift ratio")
        if ratio >= 2 - 1e-12:
            return DriftStatus.CRITICAL

        if ratio >= 1 - 1e-12:
            return DriftStatus.WARNING

        return DriftStatus.STABLE

    def detect(
        self,
        baseline: ModelMetrics,
        current: ModelMetrics,
    ) -> dict:

        degradations = {
            "faithfulness": self.relative_drop(
                baseline.faithfulness,
                current.faithfulness,
            ),
            "answer_relevancy": self.relative_drop(
                baseline.answer_relevancy,
                current.answer_relevancy,
            ),
            "hallucination_rate": max(
                0.0,
                current.hallucination_rate
                - baseline.hallucination_rate,
            ),
            "latency_ms": self.relative_increase(
                baseline.latency_ms,
                current.latency_ms,
            ),
            "throughput": self.relative_drop(
                baseline.throughput,
                current.throughput,
            ),
        }

        results = []
        alerts = []
        drift_ratios = []

        for metric, degradation in degradations.items():

            threshold = getattr(self.thresholds, metric)

            if not finite_number(degradation) or not isfinite(degradation * 100):
                raise DriftValidationError("Unrepresentable drift percentage")
            status = self.classify(
                degradation,
                threshold,
            )

            drift_ratios.append(
                degradation / threshold
            )

            result = DriftResult(
                metric=metric,
                baseline=getattr(baseline, metric),
                current=getattr(current, metric),
                degradation=round(degradation * 100, 4),
                threshold=round(threshold * 100, 4),
                status=status.value,
                unit=(
                    "percentage_points"
                    if metric == "hallucination_rate"
                    else "percent"
                ),
            )

            results.append(asdict(result))

            if status != DriftStatus.STABLE:
                alerts.append({
                    "metric": metric,
                    "severity": status.value,
                    "message": (
                        f"{metric}: "
                        f"{status.value} degradation detected"
                    ),
                })

        statuses = [
            result["status"]
            for result in results
        ]

        if DriftStatus.CRITICAL.value in statuses:
            overall = DriftStatus.CRITICAL

        elif DriftStatus.WARNING.value in statuses:
            overall = DriftStatus.WARNING

        else:
            overall = DriftStatus.STABLE

        drift_score = min(
            100.0,
            max(drift_ratios) * 50,
        )

        return {
            "timestamp": datetime.now(
                timezone.utc
            ).isoformat(),
            "status": overall.value,
            "drift_score": round(drift_score, 2),
            "baseline": asdict(baseline),
            "current": asdict(current),
            "metrics": results,
            "alerts": alerts,
            "alert_count": len(alerts),
        }
