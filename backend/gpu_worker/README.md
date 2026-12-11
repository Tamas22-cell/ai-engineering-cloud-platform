# Standalone LoRA / QLoRA GPU worker

Runs **only when explicitly invoked** on a CUDA-enabled machine. It is not
connected to the Render API and never deploys a model automatically.

From the `backend` directory, in a **separate GPU virtual environment**:

```powershell
python -m pip install -r gpu_worker/requirements-gpu.txt
python -m gpu_worker.train_adapter --config gpu_worker/example_config.json
```

Create `data/train.jsonl` first, with one JSON object per line, e.g.:

```json
{"text":"Question: What is LoRA? Answer: A parameter-efficient adapter method."}
```

Use at least two records and a dataset you are authorized to train on.
Edit `model_id`, `dataset_id`, `output_dir`, and `method` in the config.
Use `"method": "qlora"` for NF4 4-bit quantized base weights.

The worker saves adapter weights, tokenizer, and training metadata to the
configured output directory. This is **training only**: no evaluation, model
registry update, or staging promotion. Do not treat training loss as a
benchmark score. GPU memory requirements depend on the base model and sequence
length. Use a dedicated machine with compatible CUDA/PyTorch drivers.
