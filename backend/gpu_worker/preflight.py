"""Preflight checks for standalone GPU adapter training and evaluation.

No model download, training, or cloud deployment is performed.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from adapter_training_plan import AdapterTrainingPlan
from gpu_worker.evaluate_adapter import load_heldout


def preflight(config_path: Path, heldout_path: Path) -> dict:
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
    try:
        import torch
        cuda = bool(torch.cuda.is_available())
        device = torch.cuda.get_device_name(0) if cuda else None
    except ImportError:
        cuda, device = False, None
    return {
        "config_valid": True,
        "training_rows": count,
        "heldout_rows": eval_count,
        "method": plan["method"],
        "cuda_available": cuda,
        "gpu_name": device,
        "ready_for_gpu_training": cuda,
        "training_started": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate LoRA/QLoRA datasets and CUDA availability")
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--heldout", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(preflight(args.config, args.heldout), indent=2))


if __name__ == "__main__":
    main()
