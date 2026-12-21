# Standalone LoRA / QLoRA GPU worker

Runs **only when explicitly invoked** on a CUDA-enabled machine. It is not
connected to the Render API and never deploys a model automatically.
All commands below are run from the `backend` directory in a **separate GPU
virtual environment**, not the production Render environment.

## 1. Prepare environment (Windows PowerShell)

```powershell
py -3.12 -m venv .venv-gpu
.\.venv-gpu\Scripts\python.exe -m pip install --upgrade pip
.\.venv-gpu\Scripts\python.exe -m pip install -r gpu_worker/requirements-gpu.txt
.\.venv-gpu\Scripts\python.exe -c "import torch; print('CUDA:', torch.cuda.is_available()); print('GPU:', torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'none')"
```

PyTorch CUDA wheel selection depends on the local NVIDIA driver. If the
default install does not expose CUDA, follow the official PyTorch installation
selector for the installed driver; do not assume that installing the worker
requirements provides a compatible GPU runtime.

## 2. Prepare two *different* JSONL datasets

`data/train.jsonl` contains at least two records, each with a nonempty
`text` field:

```json
{"text":"Question: What is LoRA? Answer: A parameter-efficient adapter method."}
{"text":"Question: What is QLoRA? Answer: LoRA with a quantized base model."}
```

`data/heldout.jsonl` contains records with `prompt` and `reference`:

```json
{"prompt":"Question: What is LoRA? Answer:","reference":" A parameter-efficient adapter method."}
```

These rows are **format examples only**, not a meaningful evaluation
benchmark. For a credible held-out score, use independently curated prompts
that were never used in training. Exact match is a narrow string metric.

Edit `gpu_worker/example_config.json` for the chosen model, training data,
output directory, and method. `lora` is the lighter default. `qlora`
uses NF4 4-bit quantization and requires compatible bitsandbytes/CUDA.

## 3. Validate before downloading or training

```powershell
.\.venv-gpu\Scripts\python.exe -m gpu_worker.preflight --config gpu_worker/example_config.json --heldout data/heldout.jsonl
```

Check dataset counts, GPU name, `gpu_probe_status`, and the measured free/total/used VRAM in bytes on CUDA device 0. BF16 support and the visible device count are also reported. Use `--min-free-vram-gib 4` (example threshold, not a model-specific recommendation) to require at least 4 GiB free before reporting readiness. Missing or invalid hardware measurements fail closed; no memory gate is enforced unless requested. The snapshot is not continuous GPU utilization monitoring. A true `ready_for_gpu_training` indicates only the preflight checks passed; it does not guarantee model fit, dependency compatibility, or successful training. The trainer is not automatically started and does not enforce this optional preflight threshold. The preflight does not download weights or run training. If CUDA is false, stop: a GPU worker is needed. It rejects identical training/evaluation
file paths but **does not detect duplicated examples across different files**.

## 4. Train and evaluate

```powershell
.\.venv-gpu\Scripts\python.exe -m gpu_worker.train_adapter --config gpu_worker/example_config.json
.\.venv-gpu\Scripts\python.exe -m gpu_worker.evaluate_adapter --adapter-dir artifacts/lora-adapter --dataset data/heldout.jsonl --max-new-tokens 64
```

The trainer saves adapter weights, tokenizer, training metadata and a
SHA-256 adapter manifest. Evaluation verifies those artifacts and saves an
immutable `evaluation-<sha256>.json` report. The evaluation dataset is
identified by `sha256:<digest>`; create an MLOps run with that exact
`dataset_version` before importing the report.

## 5. Import evaluation into the dashboard

In the **Evaluation Lab / Experiment Tracking** dashboard, choose the
generated evaluation JSON report, select a `running` experiment run with
the matching evaluation dataset version, and import. Developer/admin access
is required. The API stores only selected metrics and report provenance;
it **does not cryptographically verify an uploaded report against the local
adapter or dataset**. Do not treat imported metrics as independently verified.

## Safety and limitations

- No automatic deployment, staging promotion or modification of the live API.
- Never commit model weights, training datasets, secrets, or GPU virtualenvs.
- Training loss is not a held-out evaluation metric.
- Real GPU training and generation remain **unverified until executed on
  compatible CUDA hardware**. CI covers CPU-safe tests and PostgreSQL writes.
- Training and evaluation on untrusted models/datasets are not supported.
