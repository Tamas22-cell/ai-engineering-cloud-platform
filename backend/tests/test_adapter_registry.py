"""Adapter manifest integrity tests; no GPU or network required."""
import json

import pytest

from gpu_worker.adapter_registry import register_adapter, verify_adapter


def _create_adapter(tmp_path):
    (tmp_path / "training_metadata.json").write_text(json.dumps({
        "status": "completed", "model_id": "test/model",
        "dataset_id": "test-dataset", "method": "lora",
    }), encoding="utf-8")
    (tmp_path / "adapter_config.json").write_text('{"r":8}', encoding="utf-8")
    (tmp_path / "adapter_model.safetensors").write_bytes(b"test-adapter-weights")


def test_register_and_verify(tmp_path):
    _create_adapter(tmp_path)
    manifest = register_adapter(tmp_path)
    assert manifest["type"] == "peft_adapter"
    assert verify_adapter(tmp_path) is True


def test_tampering_detected(tmp_path):
    _create_adapter(tmp_path)
    register_adapter(tmp_path)
    (tmp_path / "adapter_model.safetensors").write_bytes(b"modified")
    assert verify_adapter(tmp_path) is False


def test_no_overwrite(tmp_path):
    _create_adapter(tmp_path)
    register_adapter(tmp_path)
    with pytest.raises(FileExistsError):
        register_adapter(tmp_path)


def test_rejects_missing_weights(tmp_path):
    _create_adapter(tmp_path)
    (tmp_path / "adapter_model.safetensors").unlink()
    with pytest.raises(ValueError, match="weight"):
        register_adapter(tmp_path)


def test_rejects_incomplete_training(tmp_path):
    _create_adapter(tmp_path)
    metadata_path = tmp_path / "training_metadata.json"
    data = json.loads(metadata_path.read_text(encoding="utf-8"))
    data["status"] = "failed"
    metadata_path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="completed"):
        register_adapter(tmp_path)
