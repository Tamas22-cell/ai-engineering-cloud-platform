"""Validated LoRA/QLoRA training plans.

Planning only: does not download weights, reserve GPUs, or train models.
Actual PEFT execution must run in a separate GPU worker.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Literal


@dataclass(frozen=True)
class AdapterTrainingPlan:
    model_id: str
    dataset_id: str
    method: Literal["lora", "qlora"] = "lora"
    rank: int = 16
    alpha: int = 32
    dropout: float = 0.05
    learning_rate: float = 0.0002
    epochs: int = 3
    batch_size: int = 1
    gradient_accumulation_steps: int = 8
    max_sequence_length: int = 1024
    seed: int = 42

    def validate(self) -> dict:
        if not self.model_id.strip() or not self.dataset_id.strip():
            raise ValueError("model_id and dataset_id are required")
        if self.method not in ("lora", "qlora"):
            raise ValueError("method must be lora or qlora")
        if self.rank not in (4, 8, 16, 32, 64):
            raise ValueError("rank must be 4, 8, 16, 32, or 64")
        if self.alpha < self.rank or self.alpha > self.rank * 4:
            raise ValueError("alpha must be between rank and 4*rank")
        if not 0 <= self.dropout < 1:
            raise ValueError("dropout must be in [0, 1)")
        if not 0 < self.learning_rate <= 0.001:
            raise ValueError("learning_rate must be in (0, 0.001]")
        if not 1 <= self.epochs <= 20:
            raise ValueError("epochs must be between 1 and 20")
        if not 1 <= self.batch_size <= 64:
            raise ValueError("batch_size must be between 1 and 64")
        if not 1 <= self.gradient_accumulation_steps <= 128:
            raise ValueError("gradient_accumulation_steps must be between 1 and 128")
        if not 128 <= self.max_sequence_length <= 8192:
            raise ValueError("max_sequence_length must be between 128 and 8192")
        if not 0 <= self.seed <= 2_147_483_647:
            raise ValueError("seed out of range")
        result = asdict(self)
        result["effective_batch_size"] = self.batch_size * self.gradient_accumulation_steps
        result["quantization_bits"] = 4 if self.method == "qlora" else None
        result["requires_gpu_worker"] = True
        result["status"] = "validated_plan_only"
        return result
