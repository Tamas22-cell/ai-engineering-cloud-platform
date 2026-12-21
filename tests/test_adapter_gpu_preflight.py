"""CPU-safe GPU worker preflight tests."""
import json
import sys
from contextlib import nullcontext
from types import SimpleNamespace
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


def fake_cuda(monkeypatch, *, available=True, free=6 * 1024**3, total=12 * 1024**3):
    cuda = SimpleNamespace(
        is_available=lambda: available,
        device_count=lambda: 1,
        get_device_name=lambda index: "Fixture GPU",
        mem_get_info=lambda index: (free, total),
        device=lambda index: nullcontext(),
        is_bf16_supported=lambda: True,
    )
    monkeypatch.setitem(sys.modules, "torch", SimpleNamespace(cuda=cuda))
    return cuda


def test_gpu_memory_gate_passes_at_boundary(tmp_path, monkeypatch):
    config, _, heldout = setup_files(tmp_path)
    fake_cuda(monkeypatch)
    result = preflight(config, heldout, min_free_vram_gib=6)
    assert result["gpu_probe_status"] == "measured"
    assert result["vram_free_bytes"] == 6 * 1024**3
    assert result["vram_total_bytes"] == 12 * 1024**3
    assert result["vram_used_bytes"] == 6 * 1024**3
    assert result["bf16_supported"] is True
    assert result["memory_gate"] == "passed"
    assert result["ready_for_gpu_training"] is True
    assert result["model_fit_verified"] is False


def test_insufficient_vram_blocks_readiness(tmp_path, monkeypatch):
    config, _, heldout = setup_files(tmp_path)
    fake_cuda(monkeypatch)
    result = preflight(config, heldout, min_free_vram_gib=7)
    assert result["cuda_available"] is True
    assert result["memory_gate"] == "insufficient"
    assert result["ready_for_gpu_training"] is False


def test_cuda_unavailable_never_reports_zero_vram(tmp_path, monkeypatch):
    config, _, heldout = setup_files(tmp_path)
    fake_cuda(monkeypatch, available=False)
    result = preflight(config, heldout, min_free_vram_gib=1)
    assert result["gpu_probe_status"] == "cuda_unavailable"
    assert result["vram_free_bytes"] is None
    assert result["memory_gate"] == "unavailable"
    assert result["ready_for_gpu_training"] is False


def test_driver_probe_failure_blocks_readiness(tmp_path, monkeypatch):
    config, _, heldout = setup_files(tmp_path)
    cuda = fake_cuda(monkeypatch)
    def failed(index):
        raise RuntimeError("Driver unavailable")
    cuda.mem_get_info = failed
    result = preflight(config, heldout)
    assert result["gpu_probe_status"] == "probe_failed"
    assert result["ready_for_gpu_training"] is False


@pytest.mark.parametrize("free,total", [(-1, 100), (101, 100), (0, 0), (True, 100)])
def test_invalid_memory_measurement_is_rejected(tmp_path, monkeypatch, free, total):
    config, _, heldout = setup_files(tmp_path)
    fake_cuda(monkeypatch, free=free, total=total)
    result = preflight(config, heldout)
    assert result["gpu_probe_status"] == "probe_failed"
    assert result["vram_total_bytes"] is None
    assert result["ready_for_gpu_training"] is False


@pytest.mark.parametrize("minimum", [0, -1, float("nan"), float("inf"), True, "4"])
def test_invalid_memory_limit_is_rejected(tmp_path, minimum):
    config, _, heldout = setup_files(tmp_path)
    with pytest.raises(ValueError, match="Minimum free VRAM"):
        preflight(config, heldout, min_free_vram_gib=minimum)


def test_missing_torch_has_no_memory_measurements(tmp_path, monkeypatch):
    config, _, heldout = setup_files(tmp_path)
    monkeypatch.setitem(sys.modules, "torch", None)
    result = preflight(config, heldout)
    assert result["gpu_probe_status"] == "torch_missing"
    assert result["vram_free_bytes"] is None
    assert result["ready_for_gpu_training"] is False
