"""Offline adapter Evaluation Lab report tests."""
import json

import pytest

from gpu_worker.adapter_registry import register_adapter
from gpu_worker.evaluation_bridge import build_adapter_evaluation, save_adapter_evaluation


def _adapter(path):
    (path / "training_metadata.json").write_text(json.dumps({
        "status": "completed", "model_id": "test/model", "dataset_id": "train-v1",
        "method": "qlora", "train_loss": 0.3,
    }), encoding="utf-8")
    (path / "adapter_config.json").write_text("{}", encoding="utf-8")
    (path / "adapter_model.safetensors").write_bytes(b"test")
    register_adapter(path)


def test_build_report(tmp_path):
    _adapter(tmp_path)
    report = build_adapter_evaluation(
        tmp_path, evaluation_dataset_id="heldout-v1",
        metrics={"accuracy": 0.8}, evaluator_id="eval-script-v1",
    )
    assert report["evaluation_dataset_id"] == "heldout-v1"
    assert report["evaluation_performed_by_this_module"] is False
    assert report["training_loss_not_evaluation"] == 0.3
    assert len(report["report_sha256"]) == 64
    saved = save_adapter_evaluation(tmp_path, report)
    assert saved.exists()
    with pytest.raises(FileExistsError):
        save_adapter_evaluation(tmp_path, report)


def test_rejects_tampered_adapter(tmp_path):
    _adapter(tmp_path)
    (tmp_path / "adapter_model.safetensors").write_bytes(b"tampered")
    with pytest.raises(ValueError, match="integrity"):
        build_adapter_evaluation(
            tmp_path, evaluation_dataset_id="heldout-v1",
            metrics={"accuracy": 0.8}, evaluator_id="eval-script-v1",
        )


@pytest.mark.parametrize("metrics", [{}, {"accuracy": float("nan")}, {"accuracy": True}])
def test_rejects_invalid_metrics(tmp_path, metrics):
    _adapter(tmp_path)
    with pytest.raises(ValueError):
        build_adapter_evaluation(
            tmp_path, evaluation_dataset_id="heldout-v1",
            metrics=metrics, evaluator_id="eval-script-v1",
        )
