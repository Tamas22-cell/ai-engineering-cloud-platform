"""Adapter report API schema tests (no database or GPU required)."""
import pytest
from pydantic import ValidationError

from api.experiments import AdapterEvaluationImport


def _report():
    return {
        "schema_version": 1,
        "type": "adapter_evaluation_record",
        "base_model_id": "test/model",
        "training_dataset_id": "train-v1",
        "evaluation_dataset_id": "eval-v1",
        "method": "lora",
        "evaluator_id": "exact-match-v1",
        "metrics": {"exact_match": 0.75, "sample_count": 4.0},
        "report_sha256": "a" * 64,
        "adapter_manifest_sha256": "b" * 64,
        "evaluation_performed_by_this_module": True,
    }


def test_adapter_import_schema():
    assert AdapterEvaluationImport(**_report()).metrics["exact_match"] == 0.75


@pytest.mark.parametrize("metrics", [{"exact_match": float("nan")}, {"": 0.1}, {"a" * 81: 0.2}])
def test_adapter_import_rejects_bad_metrics(metrics):
    report = _report()
    report["metrics"] = metrics
    with pytest.raises(ValidationError):
        AdapterEvaluationImport(**report)


def test_adapter_import_rejects_wrong_method():
    report = _report()
    report["method"] = "full-finetune"
    with pytest.raises(ValidationError):
        AdapterEvaluationImport(**report)
