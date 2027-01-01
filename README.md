# AI Engineering Cloud Platform

<div align="center">

[![AI Engineering Cloud Platform hero](./0440FF6D-F303-423D-9760-1CAFDCF56B8E.png)](https://ai-engineering-cloud-platform.vercel.app/)

### AI Engineering — Cloud · Agents · RAG · MLOps

<table><tr><td width="50%"><img src="./08CD1F7C-C8DA-4DC5-9310-DD9049ECBA9E.png" alt="AI Engineering visual 2" width="100%" /></td><td width="50%"><img src="./5BB3FDCC-EFC3-48E5-B018-D2D925714F45.png" alt="AI Engineering visual 3" width="100%" /></td></tr></table>

</div>

A standalone engineering portfolio project by Tamas Nemeth.

## Portfolio review guide

For a quick technical review, start with the live demo and the evidence below.

| Area | Evidence and limitations |
| --- | --- |
| RAG evaluation | [Evaluation instructions](#ragas-evaluation-optional) and [retrieval benchmark](#rag-retrieval-quality-measurement). Reported scores use small, labeled datasets. |
| QLoRA | [GPU worker guide](backend/gpu_worker/README.md). The recorded RTX 3060 run is a one-step smoke test; held-out exact match was 0.0 on two samples. |
| Security | [AI Security Lab](frontend/src/app/AiSecurityLab.tsx) runs local heuristic fixtures. It does not block production requests or establish security guarantees. |
| Model serving | [vLLM benchmark report](backend/llm_benchmark_report.json) records a local run at four concurrency levels. Results are historical; production serving remains unverified. |

## Start here

1. **Open the [live platform](https://ai-engineering-cloud-platform.vercel.app/).**
2. **Try the public RAG demo** with its built-in sample documents. It is a static preview and does not call an LLM or accept PDF uploads.
3. **Explore the architecture** in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
4. **For authenticated workflows**, sign in to use the Agent and private RAG modules. Current service checks are available from the DevOps panel.

## Windows local development preflight

Run `./scripts/start-dev.ps1` from Windows PowerShell to check the existing Python 3.12 environment, dependencies and local Ollama models. Use `-Install` only for an intentional dependency installation. Use `-PrepareRag` to explicitly generate benchmark outputs; existing outputs are not overwritten. Keep optional RAGAS dependencies in a separate environment to avoid changing backend pins. The local benchmark timeout is 180 seconds; the server default remains 45 seconds. No Docker services or model downloads are started by this script.

## Engineering Documentation

| Document | Description |
|----------|-------------|
| [Architecture](docs/ARCHITECTURE.md) | System architecture and technology stack |
| [Architecture Decisions](docs/adr/) | Eight architectural decision records |
| [Production Runbook](docs/PRODUCTION_RUNBOOK.md) | Operational procedures |
| [Incident Response](docs/INCIDENT_RESPONSE.md) | Incident management |
| [Disaster Recovery](docs/DISASTER_RECOVERY.md) | Backup and recovery |
| [Changelog](CHANGELOG.md) | Platform development milestones |
| [Production Readiness](docs/PRODUCTION_READINESS.md) | Release gates and verification status |
| [Engineering Handoff](docs/RC_ENGINEERING_HANDOFF.md) | Verified December 23 milestones and outstanding production checks |
| [Release Gate v2](docs/RELEASE_GATE_V2.md) | Exact-commit six-workflow evidence procedure |
| [Monitoring](monitoring/README.md) | Observability configuration |
| [Kubernetes](k8s/README.md) | Kubernetes deployment |
| [GPU Worker](backend/gpu_worker/README.md) | LoRA and QLoRA workflows |

## Current state
- Responsive Next.js frontend on Vercel and FastAPI backend on Render; the live DevOps panel and health endpoints show current availability.
- Private RAG PDF upload, indexing, source-cited answers and measured LangGraph stage timings were verified against a real uploaded document.
- Authenticated Agent and private RAG workflows require sign-in. Hosted LLM and tool-calling modes use server-side provider configuration.
- Blockchain MCP tool discovery and a Bitcoin block lookup were verified; local Ollama, VQE and QAOA runs were also verified.
- Agent monitoring authentication and MLOps role boundaries have automated negative tests. QAOA reports an exact classical baseline for the current three-node Max-Cut graph.
- GitHub Actions runs backend tests, the frontend build, dependency security audits and Compose/Kubernetes manifest checks. [View workflow history](https://github.com/Tamas22-cell/ai-engineering-cloud-platform/actions).
- A synthetic golden-vector fixture tests ranking logic. A separate benchmark generates real query and passage embeddings from the configured provider and reports Recall@k and MRR.
- No fabricated agent counts, uptime, cloud spend, security scores or production telemetry are presented. No Azure billing account or payment card is required for this preview.

## Evaluation Lab — verified 2026-12-11

The MLOps workspace now includes dataset-aware regression comparison and a LoRA / QLoRA adapter evaluation workflow.

- Standalone GPU worker for PEFT training, adapter manifests (SHA-256), and held-out exact-match evaluation.
- Browser JSON report import, dataset matching, model registry, role-protected metric import, and PostgreSQL persistence/readback.
- Same-origin Next.js backend proxy for MLOps and adapter evaluation, with shared session refresh.
- Verified on the production dashboard: Qwen2.5-0.5B-LoRA v1.0.0 (PEFT), experiment `LoRA_Qwen2.5_Evaluation_01`, report import, saved metrics, readback and completed run.
- Observed report: exact_match = 0.0, sample_count = 2. This is a pipeline smoke test, not evidence of model quality or independently verified report authenticity.
- GitHub CI passed; the earlier PR #87 run reported 250 passing tests. PR #88 also passed CI and merged.
- QLoRA local GPU smoke test completed on 2026-12-11 (owner terminal output): RTX 3060, Qwen/Qwen2.5-0.5B, NF4 4-bit, 4 training records, 1 optimization step, 4.225 s training runtime, training loss 3.7169094. Held-out exact match 0.0 on 2 samples; report SHA-256 `daa322856270fbcd88e5cbe54e898b2daf8d30665b21fc8391de6f3cdaec3ddd`. The dashboard displays historical results; QLoRA PostgreSQL persistence and larger quality validation remain unverified. No adapter was deployed to production inference.

[GPU worker guide](backend/gpu_worker/README.md) · [Evaluation Lab PR #87](https://github.com/Tamas22-cell/ai-engineering-cloud-platform/pull/87) · [API fix PR #88](https://github.com/Tamas22-cell/ai-engineering-cloud-platform/pull/88)

Related standalone project: [AI Agent Evaluation Lab](https://github.com/Tamas22-cell/ai-agent-evaluation-lab), which benchmarks local LLM inference, accuracy, RAG and tool calling. The adapter workflow lives in this cloud platform; it is not duplicated into that standalone application.

## Try the live platform

Open the [AI Engineering Cloud Platform](https://ai-engineering-cloud-platform.vercel.app/).

### Without signing in

- **Data Engineering → CSV Quality Profiler:** Select a UTF-8, comma-separated CSV file up to 5 MB. Analysis runs in your browser; the file is not uploaded to the backend.
- **RAG → Public RAG demo:** Ask about the two built-in sample documents. This is a static demonstration: it does not call OpenAI, query a database, or accept PDF uploads.

### Sign-in required

- Sign in through either **Agents** or **RAG**; the private Agent and RAG modules share the login.
- **Agents:** Use authenticated chat and saved workflow runs. LLM and tool-calling modes use a server-side OpenAI or Hugging Face provider configuration.
- **Private RAG:** Upload and index a PDF, then ask questions about your documents and review the returned sources.
- **MLOps:** Activating a model version is admin-only.

### Check the live service

- In **DevOps**, select **Refresh status** to check the backend, database and integrations and view recent GitHub Actions runs. These statuses can change.
- Direct checks: [backend liveness](https://ai-engineering-cloud-platform.vercel.app/backend/health/live), [database readiness](https://ai-engineering-cloud-platform.vercel.app/backend/health/ready), and [integration status](https://ai-engineering-cloud-platform.vercel.app/backend/health/integrations).

## Local frontend
```bash
cd frontend
npm install
npm run build
npm run dev
```
Open http://localhost:3000.

## Local backend
```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # PowerShell: .venv\\Scripts\\Activate.ps1
pip install -r requirements.txt
uvicorn main:app --reload
```
Open http://localhost:8000/health/live.

For tests that mock OpenAI responses, explicitly select the OpenAI provider in the test; the CI default is Ollama.

The database readiness endpoint requires a configured PostgreSQL connection.
Never commit credentials. Use environment variables. JWT authentication and route-level
RBAC denial checks are implemented and covered by CI. Langfuse OTLP delivery and real RAG trace
visibility were verified; a local PostgreSQL backup restore drill also passed on 2026-11-25.

## Local AI Agent and blockchain MCP

Start the API, PostgreSQL, Redis and blockchain MCP server together:

```bash
docker compose -f docker-compose.yml -f docker-compose.mcp.yml up --build
```

The Compose override points the backend at `http://mcp:8001/mcp` using the
container service name. When running the API directly on the host, the adapter
defaults to `http://localhost:8001/mcp`; set `BLOCKCHAIN_MCP_URL` to override it.
The unified agent uses the provider selected by `LLM_PROVIDER`. To use Hugging Face
Inference Providers locally, set these values in the root `.env` file or in the
backend service environment:

```dotenv
LLM_PROVIDER=huggingface
HF_TOKEN=<your Hugging Face token>
HF_BASE_URL=https://router.huggingface.co/v1
HF_MODEL=Qwen/Qwen3.5-9B
```

Keep `HF_TOKEN` secret and configure it only on the backend. The same provider setting
also routes chat agent, tool-calling agent, unified agent and RAG answer generation.
RAG embeddings remain controlled separately by `EMBEDDING_PROVIDER` and its model/key.
For local Ollama, set `LLM_PROVIDER=ollama`, `OLLAMA_BASE_URL` and `OLLAMA_MODEL`.
Set `MONITORING_API_KEY` in the root `.env` file to pass it into the backend and enable
`GET /agent/metrics`; send it in the `X-Monitoring-Key` header. Missing
configuration returns 503 and an invalid key returns 401.

## Deployment
The Vercel frontend uses `frontend/` as the project root.
The backend is a separate service and must be deployed/configured separately.

## Verified project status — 2026-11-25

### Complete and verified
- Core FastAPI, PostgreSQL/pgvector, Redis, Docker and the Vercel/Render deployment path.
- Authenticated Agent workflow, Blockchain MCP tool discovery/call, and agent metrics authentication.
- n8n ChatGPT MCP connection and published chat workflow verified end to end on 2026-11-24; the workflow returned platform MCP status `OK`. No scheduled automation is configured because the current workflow is chat-triggered.
- Docker Desktop local Kubernetes backend deployment verified on 2026-11-25: rollout succeeded, pod `1/1 Running`, and `/health/live` plus `/health/ready` returned HTTP 200. The pod connected to local Compose PostgreSQL and Redis.
- PostgreSQL backup and restore drill passed locally on 2026-11-25: custom-format dump restored into an isolated check database with 14 public tables, 1 document and 1 chunk. The backup file remains local and is not committed.
- Langfuse OTLP delivery probe succeeded on 2026-11-25 (“Tesztspan fogadva”), and visibility of a real RAG execution trace was subsequently confirmed.
- Private RAG upload, indexing and source-verified answer on a real PDF; live stage timings were returned.
- VQE and QAOA simulation. QAOA output now includes an exact classical exhaustive-search baseline for the current three-node graph.
- Route-level RBAC denial checks for unauthenticated and insufficient-role MLOps writes.
- Real-provider RAG retrieval benchmark: Ollama `nomic-embed-text`, 1,536 dimensions, 6 queries, Recall@3 1.00 and MRR@3 1.00 on the labeled evaluation dataset.
- Latest merged commit `8615052` is deployed on Render (`live`) and Vercel (`READY`); the Render service returned HTTP 200 from `/health/live`, `/health/ready`, and `/health/integrations` during release verification.
- CI checks for the merged changes, including backend, frontend, security audit, Docker Compose and Kubernetes manifest validation.

### Still open
- **Cloud / Terraform (optional):** production cloud cluster deployment and Terraform are deferred until a provider is selected; the local Docker Desktop Kubernetes deployment is verified.
- **FinOps / Vercel:** `VERCEL_ACCESS_TOKEN` was rotated in the Render `ai-engineering-api` environment and the redeployment succeeded on 2026-11-25. Retrying `Fetch Vercel costs` with the new token still returned “Vercel FOCUS billing is not available for this account or team.” The application is configured; FOCUS billing data is unavailable for the current Vercel account/team. Use the Vercel dashboard for invoices and actual charges.


## RAG retrieval quality measurement

The provider-backed benchmark embeds its built-in passages and questions using the
currently configured `EMBEDDING_PROVIDER` (Ollama or OpenAI), ranks passages by
cosine similarity, and reports Recall@k and MRR with per-question results. It does
not access uploaded user documents or write to the database. The first measured
baseline used Ollama `nomic-embed-text` (1,536 dimensions) and scored Recall@3 1.00
and MRR@3 1.00 across six labeled questions. This result applies to this evaluation
dataset and does not guarantee retrieval quality for every user document.

Run it from the repository root after the backend container is running:

```powershell
docker compose exec backend python /app/evaluate_rag_embeddings.py
```

## RAG token usage and optional cost estimate

The authenticated `POST /rag/multi-agent/ask` endpoint returns `answer`, `sources`, `verified`, and `usage`. The dashboard displays token counts and, when pricing is configured, a USD estimate. These are **per-request estimates**, not provider invoices or persistent billing records. Embedding token costs are not included.

Configure both environment variables in the backend service (USD per million tokens):

```dotenv
OPENAI_INPUT_USD_PER_1M=<current_input_rate>
OPENAI_OUTPUT_USD_PER_1M=<current_output_rate>
```

Use verified current prices for the configured model (`gpt-4.1-mini`). If either variable is absent or invalid, `estimated_cost_usd` is `null` rather than a fabricated cost. Do not commit secrets or API keys.

## Production verification checklist

1. GitHub Actions: both backend and frontend jobs successful on the latest commit.
2. Render: `/health/live` returns HTTP 200 and `/health/ready` reports PostgreSQL connected.
3. Vercel: dashboard loads and reports backend status correctly.
4. Authenticated RAG: upload PDF, index, ask a question, verify citations and token usage.
5. Security: no API keys in frontend, JWT remains required for protected routes.
6. Langfuse: OTLP delivery and a real RAG execution trace are verified.

## Local RAG evaluation results — 2026-12-11

Owner-reported six-sample benchmark with Ollama Qwen2.5:7b: Ragas 0.4.4 faithfulness 91.67%, context precision 66.67%, context recall 91.67%; DeepEval faithfulness 91.67%, answer relevancy 100%, hallucination compliance 83.33% (higher is better for the installed version). These are historical small-sample aggregates, not live telemetry or independent validation.

## Ragas evaluation (optional)

From the configured backend environment, generate benchmark rows with the existing embedding and answer providers (public built-in dataset only):

```powershell
python prepare_ragas_benchmark.py --output ragas-input.json --retrieval-output retrieval-report.json
```

For an opt-in neural benchmark, configure a trusted local CrossEncoder model directory with `RAG_NEURAL_RERANKER_PATH` and install the optional sentence-transformers dependency separately. Add `--retrieval-mode neural --top-k 3` to benchmark generation and use new output paths. The benchmark reranks cosine candidates (up to 3 × top-k, capped at 40 and corpus size), not the production hybrid SQL candidate pool. It reuses the existing CPU-only, local-files-only reranker. The retrieval report records mode, candidate depth and model directory basename (not a weight fingerprint). These are experimental metadata, not trusted provider attestation; retain the raw report alongside the quality gate. Missing or invalid neural rankings fail, rather than silently reverting to vector search. Default vector behavior and production settings are unchanged.

For a controlled retrieval-depth experiment, add `--top-k 2` and use distinct output paths (e.g. `ragas-input-k2.json` and `retrieval-report-k2.json`). The default remains the dataset's top-k. Generate new answers from the selected contexts; never truncate an existing RAGAS report and call it a new evaluation. Evaluate the new input with the same judge and run the offline quality gate independently. Different top-k values are experimental comparisons, not compatible baselines for the strict regression gate. Production retrieval configuration and quality thresholds are unchanged.

In a separate Python environment install `backend/requirements-ragas.txt` and configure an OpenAI API key locally. Run from the backend directory:

```powershell
python evaluate_ragas.py ragas-input.json --model gpt-4.1-mini --output ragas-report.json --allow-provider-transfer
```

For local Ollama evaluation, use a separate RAGAS environment and run:

```powershell
python evaluate_ragas.py ragas-input.json --model qwen2.5:7b --provider ollama --output ragas-report.json --checkpoint ragas-progress.json
```

If interrupted, repeat the same command with `--resume`. Each completed question is saved atomically, and progress is printed as completed/total. The checkpoint must be separate from input and output; resume only from your own trusted checkpoint, with the same model weights and no concurrent writers. Input, dataset, evaluator code, judge name, engine version, metric names, scores and question order are validated; model weights and checkpoint authenticity are not attested. Only a completed full report is eligible for the quality gate. Do not publish checkpoint files.

The OpenAI judge sends public benchmark text to OpenAI and may incur costs. Never use private PDF content. Import the report in RAG → Ragas Evaluation Lab. The panel validates scores and aggregate consistency; it does not verify provenance or persist data. Real-provider scores remain unverified until an actual run succeeds.

The generation preparation command defaults to configured Ollama providers only; explicit `--allow-provider-transfer` is required for configured non-Ollama providers. Verify the configured Ollama endpoint yourself. Use the exact input and retrieval output from the same run for the offline gate:

```bash
python run_quality_gate.py --retrieval retrieval-report.json --ragas ragas-report.json --input ragas-input.json --output quality-gate.json
```

Add `--baseline previous-quality-gate.json` for regression comparison (v2 evidence only). A threshold PASS without a baseline is not regression approval. The gate checks consistency, not provider authenticity or production promotion authorization.
