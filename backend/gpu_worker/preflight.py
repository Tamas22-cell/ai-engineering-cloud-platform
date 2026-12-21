"""Preflight checks for standalone GPU adapter training and evaluation.

No model download, training, or cloud deployment is performed.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from adapter_training_plan import AdapterTrainingPlan
from gpu_worker.evaluate_adapter import load_heldout


def gpu_snapshot() -> dict:
    """Read CUDA device 0 without loading a model or starting training."""
    result = {
        "cuda_available": False,
        "gpu_name": None,
        "gpu_device_count": None,
        "gpu_device_index": None,
        "vram_total_bytes": None,
        "vram_free_bytes": None,
        "vram_used_bytes": None,
        "bf16_supported": None,
        "gpu_probe_status": "unavailable",
    }
    try:
        import torch
    except ImportError:
        result["gpu_probe_status"] = "torch_missing"
        return result

    try:
        result["cuda_available"] = bool(torch.cuda.is_available())
        if not result["cuda_available"]:
            result["gpu_probe_status"] = "cuda_unavailable"
            return result
        count = torch.cuda.device_count()
        if type(count) is not int or count < 1:
            raise ValueError("Invalid CUDA device count")
        result["gpu_device_count"] = count
        result["gpu_device_index"] = 0
        result["gpu_name"] = torch.cuda.get_device_name(0)
        free, total = torch.cuda.mem_get_info(0)
        if type(free) is not int or type(total) is not int or not 0 <= free <= total or total <= 0:
            raise ValueError("Invalid CUDA memory snapshot")
        result.update(
            vram_total_bytes=total,
            vram_free_bytes=free,
            vram_used_bytes=total - free,
            gpu_probe_status="measured",
        )
        with torch.cuda.device(0):
            result["bf16_supported"] = bool(torch.cuda.is_bf16_supported())
    except Exception:
        # A driver failure is not proof of readiness; never invent metrics.
        result["gpu_probe_status"] = "probe_failed"
    return result


def preflight(config_path: Path, heldout_path: Path, min_free_vram_gib: float | None = None) -> dict:
    if min_free_vram_gib is not None and (
        isinstance(min_free_vram_gib, bool)
        or not isinstance(min_free_vram_gib, (int, float))
        or not math.isfinite(min_free_vram_gib)
        or min_free_vram_gib <= 0
    ):
        raise ValueError("Minimum free VRAM must be a positive finite GiB value")
    raw = json.loads(config_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("Config must be a JSON object")
    allowed = set(AdapterTrainingPlan.__dataclass_fields__)
    unknown = set(raw) - allowed - {"output_dir"}
    if unknown:
        raise ValueError(f"Unknown configuration fields: {sorted(unknown)}")
    plan = AdapterTrainingPlan(**{k: v for k, v in raw.items() if k in allowed}).validate()
    train_path = Path(plan["dataset_id"]).resolve(strict=True)
    heldout_path = heldout_path.resolve(strict=True)
    if train_path == heldout_path:
        raise ValueError("Training and held-out evaluation datasets must be different files")
    count = 0
    with train_path.open(encoding="utf-8") as source:
        for index, line in enumerate(source, start=1):
            if not line.strip():
                continue
            row = json.loads(line)
            if not isinstance(row, dict) or not isinstance(row.get("text"), str) or not row["text"].strip():
                raise ValueError(f"Invalid training text at line {index}")
            count += 1
    if count < 2:
        raise ValueError("At least two training examples required")
    eval_count = len(load_heldout(heldout_path))
    gpu = gpu_snapshot()
    measured = gpu["gpu_probe_status"] == "measured"
    free = gpu["vram_free_bytes"]
    memory_gate = (
        "not_requested" if min_free_vram_gib is None
        else "unavailable" if not measured
        else "passed" if free / (1024 ** 3) >= min_free_vram_gib
        else "insufficient"
    )
    return {
        "config_valid": True,
        "training_rows": count,
        "heldout_rows": eval_count,
        "method": plan["method"],
        **gpu,
        "min_free_vram_gib": min_free_vram_gib,
        "memory_gate": memory_gate,
        "ready_for_gpu_training": bool(measured and memory_gate in ("not_requested", "passed")),
        "model_fit_verified": False,
        "training_started": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate LoRA/QLoRA datasets and CUDA availability")
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--heldout", type=Path, required=True)
    parser.add_argument("--min-free-vram-gib", type=float, default=None)
    args = parser.parse_args()
    print(json.dumps(preflight(args.config, args.heldout, args.min_free_vram_gib), indent=2))


if __name__ == "__main__":
    main()
