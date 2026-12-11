"""Standalone GPU LoRA/QLoRA trainer. Never imported by the Render API.

Usage:
  python -m gpu_worker.train_adapter --config gpu_worker/example_config.json

Install GPU dependencies separately from backend/requirements.txt.
Only run with trusted model and dataset inputs.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from adapter_training_plan import AdapterTrainingPlan


def train(config_path: Path) -> dict:
    raw = json.loads(config_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("Config must be a JSON object")
    allowed = set(AdapterTrainingPlan.__dataclass_fields__)
    unknown = set(raw) - allowed - {"output_dir"}
    if unknown:
        raise ValueError(f"Unknown configuration fields: {sorted(unknown)}")
    output_dir = Path(raw.get("output_dir", "artifacts/lora-adapter"))
    plan = AdapterTrainingPlan(**{k: v for k, v in raw.items() if k in allowed}).validate()

    # Heavy dependencies are loaded only in the GPU worker, never in the API.
    import torch
    from datasets import load_dataset
    from peft import LoraConfig, TaskType, get_peft_model, prepare_model_for_kbit_training
    from transformers import (
        AutoModelForCausalLM,
        AutoTokenizer,
        BitsAndBytesConfig,
        Trainer,
        TrainingArguments,
        DataCollatorForLanguageModeling,
        set_seed,
    )

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU is required; training was not started")
    set_seed(plan["seed"])
    tokenizer = AutoTokenizer.from_pretrained(plan["model_id"], trust_remote_code=False)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    if tokenizer.pad_token is None:
        raise ValueError("Tokenizer requires a pad or EOS token")

    model_kwargs = {"trust_remote_code": False, "device_map": "auto"}
    if plan["method"] == "qlora":
        model_kwargs["quantization_config"] = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_use_double_quant=True,
            bnb_4bit_compute_dtype=torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16,
        )
    else:
        model_kwargs["torch_dtype"] = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    model = AutoModelForCausalLM.from_pretrained(plan["model_id"], **model_kwargs)
    if plan["method"] == "qlora":
        # The quantized base is frozen. Non-reentrant checkpointing supports
        # frozen embedding inputs while preserving adapter gradients.
        model = prepare_model_for_kbit_training(
            model, gradient_checkpointing_kwargs={"use_reentrant": False}
        )
    model.config.use_cache = False

    # 'all-linear' is architecture-independent for supported PEFT models.
    lora = LoraConfig(
        task_type=TaskType.CAUSAL_LM,
        r=plan["rank"],
        lora_alpha=plan["alpha"],
        lora_dropout=plan["dropout"],
        target_modules="all-linear",
        bias="none",
    )
    model = get_peft_model(model, lora)
    if not any(parameter.requires_grad for parameter in model.parameters()):
        raise RuntimeError("No trainable adapter parameters")

    dataset = load_dataset("json", data_files=plan["dataset_id"], split="train")
    if "text" not in dataset.column_names:
        raise ValueError("JSONL training dataset must have a 'text' field")
    if len(dataset) < 2:
        raise ValueError("Training dataset needs at least two records")

    def tokenize(batch):
        return tokenizer(batch["text"], truncation=True, max_length=plan["max_sequence_length"])

    tokenized = dataset.map(tokenize, batched=True, remove_columns=dataset.column_names)
    tokenized = tokenized.filter(lambda row: len(row["input_ids"]) >= 2)
    if len(tokenized) < 2:
        raise ValueError("Training data contains insufficient usable tokens")
    args = TrainingArguments(
        output_dir=str(output_dir),
        num_train_epochs=plan["epochs"],
        per_device_train_batch_size=plan["batch_size"],
        gradient_accumulation_steps=plan["gradient_accumulation_steps"],
        learning_rate=plan["learning_rate"],
        logging_steps=10,
        save_strategy="epoch",
        save_total_limit=2,
        report_to="none",
        bf16=torch.cuda.is_bf16_supported(),
        fp16=not torch.cuda.is_bf16_supported(),
        seed=plan["seed"],
        remove_unused_columns=False,
    )
    trainer = Trainer(
        model=model,
        args=args,
        train_dataset=tokenized,
        data_collator=DataCollatorForLanguageModeling(tokenizer=tokenizer, mlm=False),
    )
    result = trainer.train()
    output_dir.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(output_dir)
    tokenizer.save_pretrained(output_dir)
    metadata = {
        "status": "completed",
        "model_id": plan["model_id"],
        "dataset_id": plan["dataset_id"],
        "method": plan["method"],
        "seed": plan["seed"],
        "train_loss": float(result.training_loss),
        "steps": int(result.global_step),
        "note": "Training loss is not a held-out evaluation metric.",
    }
    (output_dir / "training_metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    from gpu_worker.adapter_registry import register_adapter, verify_adapter
    manifest = register_adapter(output_dir)
    if not verify_adapter(output_dir):
        raise RuntimeError("Adapter manifest integrity verification failed")
    metadata["registered_artifacts"] = len(manifest["files"])
    metadata["manifest_path"] = str(output_dir / "adapter_manifest.json")
    return metadata


def main() -> None:
    parser = argparse.ArgumentParser(description="Standalone GPU adapter fine-tuning")
    parser.add_argument("--config", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(train(args.config), indent=2))


if __name__ == "__main__":
    main()
