"""Held-out exact-match evaluation for a PEFT LoRA/QLoRA adapter.

Run only on a trusted GPU machine with the optional GPU dependencies installed.
JSONL rows: {"prompt": "...", "reference": "..."}.
This is a narrow deterministic metric, not a general LLM quality assessment.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from gpu_worker.adapter_registry import verify_adapter
from gpu_worker.evaluation_bridge import build_adapter_evaluation, save_adapter_evaluation


def load_heldout(path: Path) -> list[dict[str, str]]:
    rows = []
    with path.open(encoding="utf-8") as stream:
        for index, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            row = json.loads(line)
            if not isinstance(row, dict) or not all(
                isinstance(row.get(field), str) and row[field].strip()
                for field in ("prompt", "reference")
            ):
                raise ValueError(f"Invalid prompt/reference at line {index}")
            rows.append({"prompt": row["prompt"], "reference": row["reference"]})
    if not rows:
        raise ValueError("Held-out dataset is empty")
    return rows


def exact_match(predictions: list[str], references: list[str]) -> float:
    if not predictions or len(predictions) != len(references):
        raise ValueError("Predictions and references must have equal nonzero lengths")
    return sum(a.strip() == b.strip() for a, b in zip(predictions, references)) / len(references)


def evaluate(
    adapter_dir: Path,
    dataset_path: Path,
    *,
    max_new_tokens: int = 64,
    evaluator_id: str = "exact-match-v1",
) -> dict:
    if not 1 <= max_new_tokens <= 512:
        raise ValueError("max_new_tokens must be between 1 and 512")
    if not verify_adapter(adapter_dir):
        raise ValueError("Adapter integrity verification failed")
    rows = load_heldout(dataset_path)
    manifest = json.loads((adapter_dir / "adapter_manifest.json").read_text(encoding="utf-8"))
    training_path = Path(manifest["dataset_id"])
    if training_path.is_file() and training_path.resolve() == dataset_path.resolve():
        raise ValueError("Held-out evaluation dataset must differ from training dataset")
    import hashlib
    dataset_digest = hashlib.sha256(dataset_path.read_bytes()).hexdigest()

    # Dependencies are isolated from the Render API and imported only for inference.
    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU is required; evaluation was not started")
    base_id = manifest["model_id"]
    tokenizer = AutoTokenizer.from_pretrained(base_id, trust_remote_code=False)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    if tokenizer.pad_token is None:
        raise ValueError("Tokenizer requires a pad or EOS token")
    dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    kwargs = {"trust_remote_code": False, "device_map": "auto"}
    if manifest["method"] == "qlora":
        kwargs["quantization_config"] = BitsAndBytesConfig(
            load_in_4bit=True, bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=dtype,
        )
    else:
        kwargs["torch_dtype"] = dtype
    base = AutoModelForCausalLM.from_pretrained(base_id, **kwargs)
    model = PeftModel.from_pretrained(base, str(adapter_dir), is_trainable=False)
    model.eval()
    predictions = []
    for row in rows:
        encoded = tokenizer(row["prompt"], return_tensors="pt")
        # Single-device inference; no offload or distributed device-map support.
        encoded = {key: value.to(next(model.parameters()).device) for key, value in encoded.items()}
        with torch.inference_mode():
            output = model.generate(
                **encoded, max_new_tokens=max_new_tokens,
                do_sample=False, pad_token_id=tokenizer.pad_token_id,
            )
        prompt_tokens = encoded["input_ids"].shape[-1]
        predictions.append(tokenizer.decode(output[0][prompt_tokens:], skip_special_tokens=True).strip())
    score = exact_match(predictions, [row["reference"] for row in rows])
    report = build_adapter_evaluation(
        adapter_dir,
        evaluation_dataset_id=str(dataset_path.resolve()),
        metrics={"exact_match": score, "sample_count": float(len(rows))},
        evaluator_id=evaluator_id,
    )
    report["metric_description"] = "Exact string match after whitespace trimming; greedy decoding."
    report["evaluation_dataset_sha256"] = dataset_digest
    report["evaluation_performed_by_this_module"] = True
    # Recompute digest because report content was extended after bridge construction.
    import hashlib
    canonical = json.dumps({k: v for k, v in report.items() if k != "report_sha256"},
                           sort_keys=True, separators=(",", ":"), allow_nan=False)
    report["report_sha256"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    save_adapter_evaluation(adapter_dir, report)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Held-out adapter exact-match evaluation")
    parser.add_argument("--adapter-dir", type=Path, required=True)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--max-new-tokens", type=int, default=64)
    args = parser.parse_args()
    print(json.dumps(evaluate(args.adapter_dir, args.dataset,
                              max_new_tokens=args.max_new_tokens), indent=2))


if __name__ == "__main__":
    main()
