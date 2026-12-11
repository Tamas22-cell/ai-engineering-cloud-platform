"""CPU-safe GPU worker preflight tests."""
import json
from pathlib import Path

import pytest

from gpu_worker.preflight import preflight


def setup_files(tmp_path: Path):
    train = tmp_path / "train.jsonl"
    train.write_text('{"text":"Example one"}\n{"text":"Example two"}\n', encoding="utf-8")
    heldout = tmp_path / "heldout.jsonl"
    heldout.write_text('{"prompt":"Question?","reference":"Answer"}\n', encoding="utf-8")
    config = tmp_path / "config.json"
    config.write_text(json.dumps({"model_id": "test/model", "dataset_id": str(train), "method": "lora"}), encoding="utf-8")
    return config, train, heldout


def test_preflight_validates_datasets_without_training(tmp_path):
    config, _, heldout = setup_files(tmp_path)
    result = preflight(config, heldout)
    assert result["config_valid"] is True
    assert result["training_rows"] == 2
    assert result["heldout_rows"] == 1
    assert result["training_started"] is False


def test_preflight_rejects_train_eval_leakage(tmp_path):
    config, train, _ = setup_files(tmp_path)
    with pytest.raises(ValueError, match="different files"):
        preflight(config, train)


def test_preflight_rejects_invalid_training_row(tmp_path):
    config, train, heldout = setup_files(tmp_path)
    train.write_text('{"not_text":"oops"}\n{"text":"ok"}\n', encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid training text"):
        preflight(config, heldout)
