# AI Engineering Cloud Platform - Production Readiness Audit

## Release Candidate v1.0

Assessment date: 2026-12-23 (engineering evidence update; production certification pending)

## 1. Monitoring and Observability

- [x] Prometheus metrics integration
- [x] Grafana dashboards
- [x] Alertmanager configuration
- [x] Langfuse tracing integration
- [ ] External alert delivery verification
- [ ] Production alert threshold calibration

## 2. Security

- [x] JWT authentication
- [x] Role-based access control
- [x] Redis rate limiting
- [x] CORS allowlist
- [x] Secret scanning
- [x] Dependency vulnerability auditing
- [ ] Final production security assessment
- [ ] Penetration testing

## 3. Reliability and Performance

- [x] Circuit breakers
- [x] Retry policies
- [x] Database connection timeouts
- [x] Provider timeouts
- [x] Load testing configurations
- [x] Chaos testing configurations
- [x] Measured local health-endpoint load test results (2026-12-20)
- [ ] Production AI inference load testing
- [x] Local PostgreSQL outage and readiness recovery observed
- [ ] Full chaos recovery verification, including Redis
- [ ] Production performance baseline

## 4. Cloud Infrastructure

- [x] Docker Compose
- [x] Kubernetes manifests
- [x] Startup, readiness and liveness probes
- [x] Rolling update configuration
- [x] Horizontal Pod Autoscaling configuration
- [x] Pod Disruption Budget
- [x] Terraform infrastructure configuration
- [x] Deployment and rollback script
- [x] Kubernetes and Terraform CI validation
- [x] Local Terraform apply and HPA configuration update (PR #106)
- [ ] Runtime autoscaling verification
- [ ] Runtime rollback verification
- [ ] Managed production cluster verification

## 5. AI Quality Assurance

- [x] RAG retrieval evaluation
- [x] RAGAS evaluation
- [x] LoRA and QLoRA evaluation pipeline
- [x] Model drift detection
- [x] AI quality gate engine
- [x] Regression comparison
- [x] Dataset integrity validation
- [x] Expanded 24-question benchmark
- [x] Automated regression test configuration
- [x] Real expanded retrieval benchmark execution (24 queries; Recall@3 and MRR@3 = 1.00)
- [ ] Expanded generative RAGAS benchmark
- [ ] Threshold calibration
- [ ] Production model promotion enforcement

## 6. Documentation

- [x] Architecture documentation
- [x] Architecture decision records
- [x] Production operations runbook
- [x] Incident response plan
- [x] Disaster recovery documentation
- [x] Changelog
- [x] Documentation index
- [x] Documentation pull request merged (PR #105)
- [ ] Independent documentation review

## 7. Data Protection

- [x] PostgreSQL backup procedure documented
- [x] Historical local restore drill recorded
- [x] Local PostgreSQL backup and isolated restore drill: 18 public tables (2026-12-20)
- [ ] Automated backup scheduling
- [ ] Encrypted off-site backup storage
- [ ] Production restore verification
- [ ] Measured RPO and RTO

## 8. Release Decision

Current status: RELEASE CANDIDATE

Development and infrastructure configurations
are substantially implemented.

Production readiness is not yet certified.

The stable production release requires evidence
for all applicable outstanding critical checks.

## 9. Release Gates

- [x] Documentation pull request merged
- [x] All required PR #107 checks successful (11/11); main push CI successful at d82aa66
- [x] Release candidate v1.0.0-rc.1 published
- [ ] Operational validation completed
- [ ] Final production release approved

## 10. Recorded evidence and frontend

- Local k6 baseline: 8,244 requests, 50 peak VUs, P95 6.31 ms, P99 171.28 ms, zero request failures.
- Local k6 stress: 55,785 requests, 200 peak VUs, P95 1.15 s, P99 1.38 s, zero request failures.
- Local retrieval: Ollama nomic-embed-text, 24 questions, top-k 3, 5-item request batches, Recall@3 and MRR@3 both 1.00. Not a generative accuracy claim.
- Local PostgreSQL custom-format backup and isolated restore returned 18 public tables. Row-level reconciliation and measured recovery time were not recorded.
- PR #107 added eight frontend views to the existing twelve; main commit d82aa66 passed CI and reported successful Vercel deployment. Browser interaction with every new view remains unverified.

These are dated project-owner terminal results and repository check outcomes, not independent production certification. See the Performance, AI Quality, Disaster Recovery and Production Readiness workspaces.

## Staging registry safeguards (2026-12-21)

The direct model-stage PATCH no longer permits a new staging or production transition. Staging requires the admin-only experiment promotion route, which uses the same server-side readiness policy as the preview, locks the model row, and writes an audit event. The latest MAE must be finite and nonnegative; a completed run, nonblank dataset version, and syntactically valid commit SHA are required. These are metadata checks, not independent metric attestation, a calibrated model-quality gate or an artifact deployment. Existing production labels are not changed automatically. New production registry promotion is intentionally disabled pending a trusted evaluation and release policy. Existing experiment-local active-version and rollback operations are unchanged; production promotion enforcement remains an outstanding operational gate.

## Current-commit release evidence (2026-12-21)

The dashboard now resolves the observed main branch SHA and queries CI and Secret Scanning push workflows for that exact SHA. Seven required CI jobs must report success, and Secret Scanning must succeed separately. Pending runs, absent jobs, skipped checks and failed runs cannot be shown as passing automated release checks. Terraform is included in infrastructure evidence. GitHub responses are cached for up to 60 seconds per upstream request; the dashboard is a timestamped snapshot, not an instantaneous or independent release attestation. The 18 documented operational checks and final release approval remain open. No stable release tag is published automatically.

## Repository test discovery audit (2026-12-21)

CI now uses the configured pytest discovery paths, including the legacy backend-root test modules. The monitoring authorization and agent monitoring scripts were converted to assertion-based offline tests. The approval and orchestration suites are included. Manual live unified/parallel-agent smoke scripts require explicit `--confirm-live` and do not execute at import or pytest collection. They are not live-provider CI tests. No paid inference or blockchain requests are intentionally made by this change. The two older open PRs (#82, #84) are not automatically merged because their overlap with current code requires separate review.

## Legacy pull request reconciliation (2026-12-21)

PR #82 overlaps the implemented vector/hybrid/lexical-rerank/graph retrieval modes and is not safe to merge unchanged; neural cross-encoder reranking remains a separate optional enhancement, not enabled. PR #84's missing authenticated unified-agent mode and truthful monitoring display were ported to current components. The standalone monitoring route remains in place; it is not newly exposed in the navigation because its existing server proxy lacks user-level authorization and exposes process-wide metrics. No live agent, blockchain, or model calls were performed to validate this UI. The older branches remain unchanged pending separate disposition.

## Monitoring authorization and optional neural reranking (2026-12-21)

The browser monitoring proxy forwards only the authenticated user's bearer token to the admin-only backend endpoint; it never substitutes the machine monitoring key. The original key-protected endpoint remains for machine integrations. Observability displays the global process-local metrics only after sign-in and server authorization. The standalone monitoring URL directs users to the main dashboard. Existing user-scoped workflow history is unchanged.

The explicit neural retrieval mode applies a local CrossEncoder to at most 40 already owner-scoped fused candidates. It requires a trusted local model directory configured by the operator through RAG_NEURAL_RERANKER_PATH and a separately installed optional sentence-transformers dependency. It uses CPU, local files only, no remote model code, bounded input and a single worker per process. Disabled or failed mode returns 503 rather than silently falling back. Do not enable on hosted services without capacity, security and quality evaluation. No dependency or model download has been activated by this change; CI uses mocked scores and model loading. Actual neural quality and latency remain unmeasured.

## Data quality and indexing integrity (2026-12-21)

CSV profiling preserves explicit all-empty records, rejects malformed quoting, normalizes header whitespace and enforces 50,000-row/200-column limits within the existing 5 MB browser-local file limit. Truly blank physical lines are skipped; duplicate rows count excess identical parsed values. PDF indexing rejects more than 500 pages, 500,000 extracted characters or 1,000 chunks; embeddings are requested in batches of at most 32. The complete replacement is validated before deleting prior chunks, with positive unique positions, nonblank text, consistent dimensions, finite float32-compatible nonzero vectors and exact OpenAI response indices. PostgreSQL document row locking serializes replacement transactions for the same document. Cancellation attempts rollback; provider usage already incurred is not undone. PDF extraction limits do not guarantee bounded parser CPU or memory per page. Provider/model identity and live concurrent replacement/load validation remain outstanding. Regression tests use fixtures and mocked providers; no live data or external calls were used.

## Artifact integrity and active model catalog (2026-12-21)

The artifact catalog now reads the durable experiment pointer, includes an older active version outside the recent result window, distinguishes missing or invalid active artifacts and reports whether an alternate eligible version exists. Preview, activation and inference share hash and strict regression schema/parameter checks; invalid scales, non-finite values and nonnumeric parameters are rejected. Drift baseline checks also verify artifact integrity. Training rejects non-finite results and rolls back invalid calculations. A SHA-256 digest is not a signature, provenance attestation, production quality gate or evidence of external deployment; manually supplied run metadata remains a separate trust concern. Tests use synthetic artifacts and mocked persistence, not live model promotion.

## Run lifecycle and training reproducibility (2026-12-21)

Status changes, metric writes and adapter imports obtain a fresh PostgreSQL run row lock before checking state; a terminal transition cannot race an accepted metric write through these endpoints. A disposable CI PostgreSQL two-session test checks this behavior and stale ORM state. Manual run metadata cannot set server-managed artifact, training-evidence or adapter fields; legacy records are unchanged and remain unauthenticated provenance. Training stores full dataset and split SHA-256 digests, seed, sample counts, RNG and NumPy version. The v2 dataset identifier covers actual ordered values and train/test indices, not just the seed. Old v1 identifiers remain unchanged and comparisons across identifier versions are intentionally blocked. Uploaded raw data is not retained by this evidence, so exact replay requires the original input; bitwise reproducibility across environments is not guaranteed. Training CSV rejects missing numeric values and recognizes only an explicit x,y header. No live production deployment, GPU training or model activation was performed.

## Local backup automation entry point (2026-12-21)

The opt-in local backup runner adds a separate destination, per-directory lock, checksum evidence, optional isolated restore timing and retention candidate reporting. It does not activate a schedule, delete prior archives, configure external storage or certify encryption. The existing operational backup and production recovery gates remain open until configured and verified on the intended environment. The disposable CI fixture exercises the runner without production data.

## AI quality evidence consistency (2026-12-21)

The offline gate requires the exact public generation input, retrieval rankings and RAGAS report. It verifies dataset and input hashes, full question coverage, unique ranked passage IDs, matching ordered contexts, per-question metrics and recomputed aggregate scores. Preparation saves the exact retrieval report used by generation. Non-Ollama providers require explicit transfer consent; the configured Ollama endpoint must still be checked by the operator. Invalid evidence replaces the prior report with an explicit failure. Regression comparison requires v2 baseline metadata and matching evaluator identities; old reports need regeneration. A no-baseline threshold pass is not regression approval. The gate does not attest provider execution or generator identity, and never authorizes production promotion. Production promotion remains blocked pending independently verified evaluation, calibrated thresholds and release approval. No real model calls or production releases were performed; CI uses synthetic reports.

## HTTP security hardening (2026-12-21)

Unexpected request exceptions are handled with a generic 500 response, request correlation ID, security headers and no-store caching. Application request and bootstrap failure logs use exception classes rather than raw exception text or tracebacks; logout audit failures are likewise sanitized. Validation responses preserve a bounded detail list but intentionally omit raw inputs, nested field names and custom messages (less granular client validation feedback). Unknown HTTP methods share a bounded telemetry label. Monitoring key comparison uses bytes so non-ASCII headers are rejected cleanly. Wildcard CORS configuration is rejected and environment labels are normalized before production checks. Pydantic settings error strings hide input values. This does not constitute a penetration test or a complete telemetry privacy audit: external ASGI/OTel infrastructure, downstream streaming failures, provider logs and deployment configuration need independent review. CI uses synthetic failure and authentication fixtures. Stable release approval remains outstanding.

## Disposable CI dependency recovery drill (2026-12-21)

The backend CI job now includes a real PostgreSQL and Redis stop/start exercise using only its disposable GitHub Actions service container IDs, expected images and local database/Redis URLs. It runs the actual health router, SQLAlchemy connection pool, Redis circuit breaker, rate limiter and refresh-token storage against those services. The test verifies PostgreSQL readiness failure and recovery, Redis degraded integration status while database readiness remains healthy, three real failures opening the circuit, fail-closed rate limiting, natural timed breaker recovery and post-recovery rate limiting and atomic token consumption. Successful runs upload a content-free JSON report with measured local recovery durations alongside pytest results. No application startup, private data, external LLM calls, production traffic or paid services are required. The drill does not prove production RPO/RTO, persistence of all Redis keys across abrupt failures, live reverse-proxy behavior or full deployed application recovery. The existing operational gates remain open until validated on the intended environment.

## Browser-level dashboard smoke suite (2026-12-21)

Frontend CI launches the built Next.js application and an isolated headless Chromium browser. Four smoke scenarios cover navigation across all 20 workspace views, mobile menu behavior, CSV upload and downloaded JSON summary, invalid CSV handling, rejected and successful fixture login, shared session, denied non-admin agent monitoring, sign-out cleanup and passed/pending/unavailable release evidence. API responses are deterministic intercepted fixtures; all unexpected nonlocal browser requests are blocked, and backend rewrite targets are deliberately unreachable local addresses. Playwright is installed only in a temporary CI directory, not as a runtime dependency. This verifies frontend rendering and interaction, not live provider integration, server authorization, real-account login or real iPhone Safari behavior. No production service or paid inference is invoked. Operational and stable release gates remain open.

## Real API security integration (2026-12-21)

Backend CI runs an additional opt-in disposable-service-only ASGI integration scenario against the real application routers, middleware, migrated PostgreSQL and Redis. Two unique synthetic accounts exercise registration and rate limiting, access/refresh token type separation, actual database roles, admin monitoring authorization, private PDF upload/list/delete isolation (including admin not bypassing document ownership), concurrent one-time refresh rotation, foreign logout rejection, refresh revocation, inactive-account rejection and persisted audit events. A privileged role is assigned directly to a synthetic database row only inside the isolated test. No lifespan startup, external LLM requests, hosted databases or real user accounts are involved. A successful JSON report records checks without credentials, and fixture data and known refresh tokens are removed. Rate-limit keys expire naturally. This is in-process API integration, not a production security assessment, real network reverse-proxy test or proof of access-token revocation on logout. Stable release gates remain open.

## Real pgvector retrieval integration (2026-12-21)

Backend CI additionally exercises native 1536-dimensional pgvector storage and cosine ranking on the migrated disposable PostgreSQL service, using deterministic synthetic vectors and two unique synthetic owners. It checks exact ranking and top-k, owner isolation across vector, hybrid, lexical reranking and graph modes, invalid replacement preserving old chunks, independent-session row locking and atomic replacement, and rollback after an injected database insert failure. The temporary trigger is scoped to the synthetic document and is rolled back with the failing transaction. The test removes its fixture rows and uploads a JSON report. It does not evaluate a live embedding provider, ANN performance at production scale, neural reranking or generative answer quality. No external model requests or production database operations occur.

## Real MLOps model lifecycle integration (2026-12-21)

Backend CI exercises the full in-process API and migrated PostgreSQL using three synthetic role fixtures and two deterministic regression datasets. It verifies registry and experiment creation, genuine NumPy training and metrics, degenerate training rollback, dataset and artifact hashes, role-gated activation, active inference, rollback, persisted input-drift aggregates, staging review and blocked production promotion, corrupted artifact rejection, and durable audit events. The CI commit is supplied as the training revision. No live model deployment, GPU training, real user records or external inference is involved. The report records synthetic checks and all fixture records are removed. Staging means registry state, not deployed infrastructure; this is not production promotion approval or a calibrated real-world drift assessment.

## Agent workflow integration (2026-12-21)

Backend CI exercises real FastAPI routers, LangGraph orchestration, PostgreSQL memory, prompt versions, approval storage, audit events and Redis rate limiting using synthetic accounts. Only the model and tool-provider boundaries use deterministic stubs. The scenario checks sequential same-thread owner isolation, follow-up memory, failure and simulated timeout records, prompt version activation, role/owner checks, one-time concurrent approval consumption, actual supervisor/specialist/synthesis graph execution, expired approval refusal and persisted audits. It does not establish concurrent same-thread checkpoint isolation, provider quality, real timeout latency, independent human approval, or external tool execution. No external model calls or production operations. Fixture rows are removed and JSON evidence is uploaded.

## Quantum API integration (2026-12-21)

Backend CI exercises authenticated real Quantum API routes, local Qiskit/Aer simulation, Bell measurement, QAOA and VQE against classical references, synthetic portfolio and QML, teleportation fidelity and depolarizing noise. It also executes the actual quantum LangGraph ToolNode with a deterministic provider-transport fixture, checking final response, invalid response and simulated timeout contracts. A synthetic account and disposable database/Redis are used. No QPU, provider API call, live market data or quantum advantage is claimed. JSON evidence is uploaded. Hardware and production validation remain separate.

## Monitoring delivery integration (2026-12-21)

Docker validation CI adds a real isolated Prometheus → Alertmanager → HTTP fixture delivery drill using the unchanged BackendDown rule and its 1-minute hold. It exercises authenticated scrape, synthetic HTTP 503 outage, firing delivery, recovery and resolved delivery, with JSON timing evidence. CPU, RAM and P95 thresholds receive additional synthetic promtool coverage. The temporary configuration accelerates scrape/evaluation/grouping only, not the rule's hold. No ports, production volumes, credentials, or external receiver are used; the deployed monitoring configuration is unchanged. Actual external alert delivery and production threshold calibration remain open.

## Optional external monitoring receiver (2026-12-21)

An explicit Compose overlay adds a generic Alertmanager webhook using a read-only URL file rather than embedding secrets in Git. It routes critical/warning application alerts including the aggregated P95 and 5xx rules, sends resolved notifications, disables redirects and retains TLS certificate verification. The default local-only configuration is unchanged. An offline preflight validates basic HTTPS URL syntax and an external regular file, but does not certify receiver identity, access controls or TLS and is not enforced when bypassed. CI validates configuration with a dummy URL and exercises the actual opt-in receiver configuration on its isolated network using a synthetic HTTP endpoint. No external destination is configured or activated; production delivery and threshold calibration remain open.

## Threshold calibration evidence (2026-12-21)

A read-only loopback Prometheus query helper collects 24–168 hour aggregate baseline observations, current-threshold exceedance samples, data coverage, missing/down periods and low/unknown traffic. It refuses to treat sparse or nonfinite data as a verified baseline; HTTP review uses a documented traffic floor. Unit tests cover gaps, idle traffic and malformed responses. It does not update thresholds, collect external production telemetry, attest representative load, or approve calibration. Actual production calibration remains open until an operator reviews observed data, capacity and SLOs.

## Workflow state isolation and executor validation (2026-12-21)

The linear planner/executor/reviewer graph no longer retains process-global checkpoints keyed by user-selected thread IDs. Every execution receives explicit input state, with PostgreSQL history scoped by authenticated owner and thread at the API boundary. The thread argument and HTTP response contract are preserved. CI overlaps two real graph invocations from different authenticated users sharing the same UUID and verifies prompt and persisted-history isolation. The executor now rejects incomplete final messages and tool failures through the shared execution contract rather than accepting an earlier assistant message. Unit tests cover the invalid outcomes. This removes redundant process-global checkpoint state; it does not prove that earlier cross-owner disclosure occurred. Concurrent writes by the same owner to the same thread still have last-writer-wins semantics. Provider outputs are stubbed; independent production security assessment and penetration testing remain outstanding.

## Concurrent workflow history writes (2026-12-21)

Successful workflow responses are validated before persistence. A short PostgreSQL transaction creates the owner/thread row if missing, locks it, reads current history, appends the completed user/assistant pair, retains the latest ten messages and records the successful run atomically. No database lock is held during model inference. CI overlaps two real API calls for the same owner/new UUID, verifies both turns and success records, exercises concurrent appends on an existing row and checks rollback when success-record insertion violates a database constraint. The previous cross-owner isolation test remains. Parallel requests can still generate answers from the same prior conversation snapshot; persistence is ordered by lock acquisition, not request arrival. Intentional retention truncation remains. No automatic retries or provider idempotency guarantee; no live provider calls. Runtime schema DDL remains a separate migration concern. Independent production security assessment remains open.

## Provider tool-call protocol hardening (2026-12-21)

GPT, unified and quantum model adapters now share fail-closed validation of registered names, complete JSON-object arguments, duplicate keys in string JSON, local strict Pydantic contracts, argument size, finite JSON numbers, batch size and unique call identifiers. Unsupported schemas are rejected; missing Ollama IDs are generated uniquely. A malformed call rejects the entire batch before ToolNode dispatch. Ollama history preserves assistant tool calls and named results. Direct GitHub inspection reports a named ToolMessage and error status, and tool-chat validates final output with the same execution contract used by workflow. CI uses deterministic provider responses and local tool fixtures; strict validation can reject responses previously coerced or silently filtered. This does not certify external model compatibility, provider payload size before parsing, prompt-injection immunity, tool side-effect idempotency, or production penetration testing.

## Authentication token validation (2026-12-21)

Access and refresh token consumers share a bounded JWT decoder: signature/expiry/required claims, exact integer expiration, expected token type, nonempty bounded subject and canonical refresh UUID. Malformed tokens are rejected before user database or refresh Redis access. Login inputs have 320-character email and 1024-character password limits (registration remains 128); refresh bodies and bearer tokens have 4096-character limits. Refresh rotation removes its redundant second deletion after atomic consumption. Existing issuer-generated tokens remain compatible. Unit cases exercise malformed signed claims and oversized inputs without database/Redis use. These field bounds are not reverse-proxy/body-size limits, session-family reuse detection or immediate access-token revocation. No production security certification or live penetration testing is implied.

## Request body limits (2026-12-21)

A pure ASGI guard inside observability/CORS bounds actual body bytes before framework parsing and endpoint execution, including requests without Content-Length. Default budget 1 MiB; POST /rag/upload has 11 MiB for multipart overhead with its existing 10 MiB file limit unchanged. Duplicate, malformed or inconsistent Content-Length is rejected, incomplete disconnected bodies are not dispatched, and body read has a 30-second deadline. CI tests exact boundaries, chunked input, route scope, timeout, disconnect and response headers; existing real API PDF upload and MLOps integration remain in CI. The guard buffers up to the per-request budget before dispatch; aggregate concurrent memory usage, reverse-proxy buffering, header limits and network-layer slow clients need separate controls. No production load or DoS testing is performed.

## Process-local request admission (2026-12-21)

A fail-fast ASGI admission guard runs before body buffering, within request observability/CORS. Default per-process limits are 16 general requests, including at most 2 concurrent PDF uploads, plus 4 separate GET slots shared by liveness/readiness/metrics. Other endpoints, including integration and external delivery probes, use general capacity. Saturation returns HTTP 503 with Retry-After: 1 rather than queueing. The slot lasts until ASGI completion and is released on exceptions/cancellation. Operator settings MAX_CONCURRENT_REQUESTS (1–128), MAX_CONCURRENT_UPLOADS (1–16, capped by general limit), and MAX_CONCURRENT_PROBES (1–16) allow tuning. These conservative initial defaults are engineering choices, not production-measured capacity. They change overload behavior; validate legitimate parallel traffic, process memory, worker count and pool sizing before changing limits. Slots are per worker, not a distributed limiter; reserved probes still share the event loop, database and CPU and may themselves saturate. This bounds admitted requests, not total process RSS, upstream connections or non-cancellable background/thread work. Existing rate and body limits remain. CI deterministically tests saturation, reserved slots, upload sublimit, cancellation and header behavior, not production load or DDoS resilience.

## Database pool and inference rollback reliability (2026-12-21)

PostgreSQL pool size, overflow and acquisition timeout are validated settings: DATABASE_POOL_SIZE 5 (1–32), DATABASE_MAX_OVERFLOW 10 (0–32), DATABASE_POOL_TIMEOUT 5 seconds (1–30). Defaults explicitly preserve the previous SQLAlchemy pool budget of 15 possible connections per process. Tune against managed PostgreSQL connection capacity across all workers and replicas; no production sizing claim. Inference snapshots the resolved run ID before optional drift telemetry persistence, avoiding expired ORM access after rollback. Both direct and active predictions include drift_recorded (false when persistence fails and rollback succeeds). Rollback failure returns sanitized 503 rather than using an uncertain transaction. Legacy non-object artifact metadata is handled safely. CI injects a real SQL error only in disposable inference telemetry for a synthetic run and checks prediction validity and unchanged aggregate counts. No production database changes or live load testing.

## PostgreSQL pool observability (2026-12-21)

Authenticated Prometheus metrics expose checked-out, idle, nonnegative overflow and configured connection capacity, with two additional Grafana panels for connections and utilization. Collection performs no SQL or checkout and contains no credential/DSN labels. The disposable dependency drill checks before/during/after a genuine PostgreSQL checkout and denies unauthenticated scrape. Per-process snapshots are not atomic across all gauges, nor server-wide connection totals, and load-balanced workers can yield different snapshots. No new alert thresholds, production measurements or external service activation.

## Database query observability (2026-12-21)

SQLAlchemy cursor hooks record a Prometheus duration histogram with success/error labels only, and Grafana displays successful cursor P95 and outcome rates. Existing pool gauges remain. The disposable PostgreSQL drill verifies real cursor-error and success increments after rollback. Query text and parameters are not used in metric labels or observations. This measures cursor execution rather than full transaction/pool acquisition latency and does not count every connection failure. No database-specific threshold is activated before representative production measurements and operator review; no live performance claims.


### Agent persistence schema reliability

Alembic revision `f193ac7e042b` adopts the four existing agent persistence tables without dropping data, retains prompt version uniqueness, and adds owner/time indexes for workflow runs and approvals. Production and other deployed environments must apply migrations before serving agent traffic. Request-time agent DDL is disabled in those environments; the legacy local/development bootstrap remains for compatibility. CI verifies the migrated schema and exercises agent workflows with runtime DDL rejected. Downgrade removes only the two newly introduced indexes, preserving tables used by earlier releases. Existing incompatible hand-modified tables are not automatically repaired. Index creation can take locks; review backups and deploy sequencing before applying to a busy database. No live database migration or production performance measurement was performed.


## CI stabilization and recovery evidence (2026-12-22–23)

- PR #179: production smoke tolerates bounded Render cold starts while dependency and authorization checks remain strict; an earlier scheduled run failed during startup. This is not an uptime guarantee.
- PR #180: DevOps adds read-only production-smoke evidence with timestamp, commit and run link. Isolated browser/fixture tests are not live-account tests.
- PR #181: Kubernetes schema validation stays in normal CI (4–6 seconds in subsequent PR jobs); HPA/PDB runtime is separate and runs on main pushes and relevant PRs. Runtime validation passed in 12m59s on PR #181. Job timing is not whole-PR wall time.
- PR #182: the first isolated rollback drill failed while waiting on all pods, including the retiring revision. The corrected test checks the restored deployment generation, available replica, Ready v1 pod and actual v1 marker. The final rollback job passed in 1m58s. This is a synthetic workload; no production rollback or data-loss guarantee.
- PR #183: weekly isolated PostgreSQL backup/restore validation (Sunday 03:30 UTC) and a JSON duration report were added. The PR job passed in 35s. This is a test schedule, not scheduled production backups, and total job time is not measured production RTO.
- PR #184: the five-workflow manual release gate was merged on 2026-12-23 after CI and Secret Scanning passed and Vercel reported success. Merge commit: `1f5d7d89650dcf6935850285ba9e1a93fe24bfc8`. It does not publish releases or enforce branch/tag protection.

### Manual release evidence runbook

1. Freeze the intended main SHA. CI and Secret Scanning run on main pushes. Kubernetes Runtime Validation runs on relevant changes and nightly at 02:15 UTC. Run Kubernetes Runtime Validation, Kubernetes Rollback Validation, Disaster Recovery Validation and Backend Container Runtime manually on main if matching evidence is absent. A scheduled run may count only when its SHA matches the intended release.
2. Wait for all six workflows to complete successfully on that same SHA. Do not substitute PR results or evidence from an older commit.
3. Dispatch Release Gate on main. The hardened verifier checks the newest eligible run for each workflow, all twelve required jobs, and the actual scanning/recovery exercise steps where specified. It rejects missing, skipped, pending, failed, duplicate or incomplete evidence. If an attempt omits jobs after a partial rerun, rerun the entire workflow.
4. Save the JSON report and the linked run IDs. The report is a timestamped automated evidence snapshot, not an immutable attestation or production approval. A changed main SHA requires fresh evidence. See [Actions](https://github.com/Tamas22-cell/ai-engineering-cloud-platform/actions).
5. Separately complete the operational checklist and obtain the release approval before publishing a stable tag. Direct GitHub release creation is not prevented by this manual workflow.

The checklist above deliberately retains the 18 outstanding operational items and two final release gates. In particular, live autoscaling and rollback, production backup scheduling, encrypted off-site storage, production restore and measured RPO/RTO remain open. No new paid service, external provider request, real backup, production release, or production configuration change is authorized by the offline release evidence tests.


## December 23 hardening session and release evidence visibility

PRs #184–197 merged by the observed main commit `f0eb05b4fbb9a2f7f92da074721497756ae4a3a9`. The session strengthened the release evidence policy, patched audited pypdf and semver vulnerabilities, validated benchmark provenance and RAGAS failure evidence, hardened model drift and registry inputs, distinguished successful/degraded/failed approved workflows, checked monitoring telemetry, corrected RAG provider attribution and token cost validation, and required a confirmed Redis PING for dependency connectivity. All fourteen PRs passed their required merge checks. The final PR security audit (run 51287325208, job 158429502913) reported no known Python vulnerabilities and zero npm vulnerabilities within its configured audit scope. Main CI (51288050682) and Secret Scanning (51288051088) passed on the above SHA; Kubernetes runtime (51288051907) was still running when inspected. These are historical observations, not current live security certification.

The Production Readiness dashboard distinguishes base CI and secret scanning from the current-SHA Kubernetes runtime main-push evidence and the latest manual Release Gate run. For each additional run it checks the exact attempt, required job and exercise step; unavailable or incomplete evidence is not verified. The manual gate card describes a recorded result, not fresh revalidation of all underlying workflow states, and never authorizes release. The dashboard does not dispatch workflows. The 18 operational checklist items and two release decisions remain open.

Legacy PR #82 is superseded in scope by the current hybrid/lexical/graph retrieval and optional local neural reranker. PR #84's authenticated unified agent and admin monitoring are present in main. Both legacy branches currently conflict with main; do not merge them unchanged. Leave both open until the owner decides whether to close the original branches after review. Optional neural reranker quality and live authenticated production checks remain outstanding.

## Backup transfer integrity (2026-12-23)

Local backup and isolated restore helpers compare SHA-256 on both sides of Docker Compose archive transfers, before publishing a backup or creating the temporary restore database. The disposable CI fixture exercises both directions with deliberate transfer corruption, requiring refusal and cleanup while preserving the original fixture data. This requires sha256sum in the PostgreSQL container. A checksum is not an authenticity signature, encryption or proof of production recovery. No production backup, schedule or off-site storage is configured by this change.

## Cloud deployment contract (2026-12-23)

The Kubernetes YAML now matches Terraform's explicit internal ClusterIP service and disabled service-link environment injection. Seven additional mocked Terraform plan assertions cover service-account token isolation, service links, rolling-update availability, revision retention, rollout timing, health probe paths, Service routing and CPU/memory HPA targets and stabilization windows. These assertions complement the existing autoscaling and PDB plan checks. They do not prove actual memory-driven scaling, availability of a managed cluster, or production workload recovery. No Terraform apply, real cluster operation or resource provisioning was performed.

## Cloud container privilege hardening (2026-12-23)

Backend Kubernetes YAML and Terraform explicitly disable privileged execution and privilege escalation, drop all Linux capabilities and request RuntimeDefault seccomp. The local production Compose overlay also disables privileged execution, drops capabilities and sets no-new-privileges; it relies on the Docker runtime's configured seccomp default. Two mocked Terraform assertions verify the intended policy. The disposable HPA drill inspects the actual synthetic HTTP process's NoNewPrivs, Seccomp and effective/permitted/bounding capability sets, retaining the existing HPA/PDB checks. This is not a full restricted Pod Security Standard certification: non-root execution and read-only filesystems require application image and writable-path compatibility validation. The local Compose overlay still requires independent production configuration review, particularly inherited development database credentials and exposed ports. No production cluster, image deployment, credentials or cloud resources were changed by this PR.

## Local production Compose network exposure (2026-12-23)

The opt-in production overlay removes inherited PostgreSQL and Redis host port publications and restricts backend TCP/8000 publication to IPv4 loopback. Development Compose is unchanged. The backend still accesses data services using Compose DNS; outbound provider access is not disabled. Remote clients require a separately configured authenticated TLS reverse proxy or other approved ingress. Existing host-side database/Redis clients will no longer connect via the removed published ports when this overlay is applied. The rendered Compose configuration is checked in CI with six offline test methods and a real config contract check; no live port scan or deployment is performed. Requires Docker Compose supporting !override (2.24.4+). Database credentials, Redis authentication, network segmentation, TLS ingress, host firewall and live security assessment remain operator tasks; loopback binding is not full network isolation or production security approval.

## Production signing-key validation (2026-12-23)

Production startup rejects obvious weak JWT signing keys: whitespace/control characters, fewer than eight distinct characters, repeated patterns of up to 16 characters, and common placeholder prefixes. The existing minimum 32-character requirement, HS256 policy, and development compatibility remain. This is a conservative screening heuristic, not entropy measurement or proof of uniqueness. Ten new regression cases cover rejection, redacted errors and local compatibility. Operators must use a securely generated random signing key and review deployment compatibility before release; changing an existing key invalidates signed sessions. No existing secrets were read, generated, rotated or changed. Database credentials, Redis authentication, secret storage and production rotation drills remain open.

## Local production data-service authentication (2026-12-23)

The opt-in production Compose overlay requires dedicated PROD_POSTGRES_PASSWORD, PROD_REDIS_PASSWORD, PROD_DATABASE_URL and PROD_REDIS_URL. Redis requires a password and its healthcheck authenticates. Before deployment, run the rendered config through `python scripts/test-compose-auth-contract.py --rendered` using a pipe; do not print or save rendered credentials. CI uses synthetic values only and checks URL/password consistency, dedicated credentials and Redis commands. Existing PostgreSQL volumes retain their existing database credentials: setting POSTGRES_PASSWORD does not rotate them. Do not start the new overlay against an existing volume without an approved backup, credential migration and connectivity plan. Environment variables and Redis process arguments may be visible to privileged local administrators; this is not a secret manager, TLS or least-privilege database role implementation. Development Compose and hosted production settings remain unchanged. No live credential rotation or runtime authentication drill was performed by this change.

## Disposable production Compose authentication drill (2026-12-23)

CI starts only PostgreSQL and Redis from the real production overlay using a randomly named disposable project, fresh volumes, and generated ephemeral credentials. It verifies successful TCP PostgreSQL login and Redis ping, explicit rejection of wrong and missing passwords for both, and authenticated Redis write/read. The report records seven checks, complete project-resource cleanup, and `production_verified: false`. It refuses execution outside opted-in GitHub-hosted CI or on a non-default Docker endpoint; no live production service is contacted. This verifies fixture authentication, not production credential rotation, TLS, least-privilege roles or backend-driver connectivity.

## Encrypted local backup preparation (2026-12-23)

The `scripts/encrypted-backup.py` utility uses native age X25519 public-key encryption, verifies the source SHA-256 sidecar, refuses overwriting outputs and emits a new checksum. Decryption requires the private identity file and a private plaintext directory (POSIX permissions); on Windows operators must separately restrict ACLs. Use an installed trusted age executable, Python 3.11+, and a local filesystem supporting hard links. Keep source archives and identities protected; do not commit keys or database data. Generate/store the recovery identity independently of the archive and verify recovery before relying on it. Do not delete the original backup until a separate verified retention decision. Example encryption: `python scripts/encrypted-backup.py /private/backup.dump /private/backup.dump.age --recipient AGE_PUBLIC_RECIPIENT` (replace placeholders). Decryption: `python scripts/encrypted-backup.py /private/backup.dump.age /private/restore/backup.dump --identity /secure/identity.txt`. The destination directory must already exist. SHA-256 is not a signature; age authenticates ciphertext integrity but not sender identity. The script does not protect against a hostile local filesystem or concurrent source mutation; run on completed immutable archives. The DR workflow exercises seven synthetic encryption cases and an actual disposable PostgreSQL fixture restore, without uploading archives or identities. No production data was encrypted, no off-site destination was chosen or connected, no paid resources created, and no production recovery claim is made. Off-site storage, key custody, schedule and production RPO/RTO remain open.

## Off-site backup upload preparation (2026-12-23)

`scripts/offsite-backup.py` is an explicit opt-in S3 upload utility for completed immutable archives created by the age backup pipeline. It checks the archive name, checksum and native age header, snapshots the bytes, supplies a SHA-256 checksum and conditional If-None-Match: * on a single PUT, then reads the entire uploaded object (specific version when returned) and verifies size and SHA-256. A native age header alone is not cryptographic proof of encryption: only supply trusted archives generated by the preceding encryption utility. Use Python 3.11+ and a trusted recent boto3/botocore supporting conditional PutObject and ChecksumSHA256. Configure short-lived credentials through the normal AWS SDK credential chain and a dedicated private bucket/prefix with only required PutObject/GetObject/GetObjectVersion permissions. Example: `python scripts/offsite-backup.py /private/backup.dump.age --bucket YOUR_BUCKET --prefix database/backups --confirm-encrypted-upload` (replace placeholders; optional --endpoint for a trusted HTTPS S3-compatible service). Verify endpoint, account, bucket policy, public access block, retention, versioning and provider support before enabling. No fallback to unconditional PUT, no remote deletion, no credentials or private keys in the repository. Maximum archive size 512 MiB; multipart, retries after ambiguous upload success, authenticated manifests and independent restore from remote storage are not implemented. A failed readback may leave a remote object; inspect manually. Offline CI uses real synthetic age ciphertext and an in-memory S3 boundary fixture, not a real provider. Six test methods verify integrity, overwrite rejection, invalid destination and invalid local input. No actual bucket or production upload is configured, no production data transmitted, and no new service activated. Off-site storage and production restore gates remain open.

## Windows local backup schedule preparation (2026-12-23)

`pwsh -File scripts/register-local-backup-schedule.ps1 -BackupDirectory 'D:\\ProtectedBackups'` previews a daily local-time 03:30 task, using the existing local Compose backup runner with isolated restore verification. Replace the example path with an existing trusted encrypted volume outside the repository and OneDrive. Add `-Register` only after reviewing the preview, ensuring sufficient disk capacity, protecting the destination ACLs and verifying Docker is running under the intended Windows user. The task runs with limited privileges in the current user's interactive session; a powered-off PC, logged-out user or unavailable Docker can prevent backups. It does not wake the machine, start Docker, replace an existing task, automatically remove archives, upload to S3 or schedule hosted production backups. The two-hour task execution limit can interrupt an unusually long backup or restore; inspect incomplete artifacts and temporary databases after interruption. Preview tests check invalid paths/time/project, default/custom scheduling and no-registration behavior. Actual Windows registration and scheduled execution are not exercised by Linux CI. A host-specific production schedule, off-site storage, key custody and measured production recovery remain open. No scheduler was activated by this change.

## Backend non-root container contract (2026-12-23)

Backend image and production Compose, Kubernetes and Terraform specify UID/GID 10001. The image includes a dedicated writable home and standard temporary directory, keeps application source owned by root, and disables Python bytecode writes. Existing privilege escalation, capabilities and seccomp restrictions remain. The actual image CI builds the backend and checks its default user, filesystem permissions and HTTP liveness without external network access; the Kubernetes synthetic drill checks process UID/GID and existing security state. Development bind mounts may need compatible read permissions; optional local artifact paths must be writable by the application user. No live deployment, migration, mounted-volume ownership changes, read-only root filesystem or full provider inference test performed. Existing production images must be rebuilt before applying the deployment policy. The Backend Container Runtime workflow is required by the expanded release gate (PR #216).

## CI dependency caching and PR concurrency (2026-12-23)

The main CI workflow uses setup-python's pip download cache keyed by backend/requirements.txt and setup-node's npm cache keyed by frontend/package-lock.json. Frontend installation uses npm ci for lockfile consistency. Package installation, vulnerability auditing, browser checks, integration drills and all existing jobs remain mandatory. Only superseded runs of the same pull request are eligible for cancellation; main and manual runs use their own run IDs to preserve release evidence. No Kubernetes stabilization policy, release gate or test threshold is changed. Cold cache runs may not be faster; compare successful warm-cache job durations with equivalent earlier jobs before claiming a speedup. Docker layer caching is deferred until the build context and cache trust policy are reviewed.

## Bounded actual model inference load (2026-12-23)

The existing disposable MLOps CI drill now exercises 300 authenticated active-version prediction requests: 100 each at closed-loop concurrency 1, 4 and 8. It verifies prediction values, exact artifact version, successful drift telemetry and the persisted aggregate counts. Each stage reports nearest-rank P50/P95/P99 of successful in-process ASGI requests, throughput, error rate and observed in-flight count. All requests must succeed; the existing 15-second per-request timeout and new 60-second stage timeout bound execution. No arbitrary production latency threshold is imposed. Results are included in mlops-integration-results.json. This tests the real lightweight regression model and PostgreSQL integration, not external LLM inference, GPU capacity, HTTP/TLS network latency or hosted production performance. No paid calls, production traffic or new infrastructure are used. Production inference load and representative production baseline remain open.

## Recovery objective measurement (2026-12-23)

The disposable encrypted PostgreSQL fixture now measures a conservative elapsed age of a pre-backup committed marker at a simulated recovery cutoff, and monotonic elapsed time from decryption through verified restore. It inserts a separate committed row after the backup, confirms both source rows exist, and verifies that the restored archive contains only the original row with its expected vector. The DR artifact `recovery-objectives-results.json` records both timings and the observed one-row post-backup loss in the fixture. The workflow fails if this evidence is missing. This is a bounded recovery experiment using synthetic data, not a production incident: source remains online, the archive is local, infrastructure provisioning, off-site fetch, failover, application recovery and real backup cadence are excluded. The marker age is an upper bound for the deliberately chosen pre-backup marker, not a measured production RPO or guaranteed RTO. Production recovery objectives remain open until validated on the intended environment.

## Engineering handoff — 2026-12-23

The eight-point engineering workstream is documented in [RC_ENGINEERING_HANDOFF.md](RC_ENGINEERING_HANDOFF.md). The seven implementation PRs #210–#216 are merged; the eighth item is this documentation reconciliation. The automated release gate is defined in [RELEASE_GATE_V2.md](RELEASE_GATE_V2.md). All 18 outstanding operational checks and both release decisions above remain open; historical local and disposable CI results are not production certification. The release candidate remains the release status until exact-main evidence and separate operational approval are recorded.


## Year-end engineering and operational evidence — 2026-12-31

Evidence candidate: `ce9e770c121ecc7818f7345fb4c53610da65327e`. This is a dated snapshot, not evidence for later commits.

- PRs [#243](https://github.com/Tamas22-cell/ai-engineering-cloud-platform/pull/243)–[#246](https://github.com/Tamas22-cell/ai-engineering-cloud-platform/pull/246) merged: Windows backup scheduler compatibility, Python 3.12/Ollama bootstrap, resumable local RAGAS evaluation, and expanded release policy.
- [Release Gate run 53001508018](https://github.com/Tamas22-cell/ai-engineering-cloud-platform/actions/runs/53001508018): successful policy tests and verification of six workflows and fourteen required jobs on the candidate SHA.
- Vercel production deployment was observed READY, with Git source matching the candidate SHA.
- [Production smoke run 53001980413](https://github.com/Tamas22-cell/ai-engineering-cloud-platform/actions/runs/53001980413): public backend liveness, database readiness, Redis integration, anonymous metrics rejection and frontend security header checks passed. This is not a full security audit or production load test.

### Local RAGAS measurement

Project owner terminal output reported status COMPLETED, 50/50 samples, using the local Ollama judge `qwen2.5:7b` on the RTX 3060 workstation. Comparison with the existing configured thresholds:

| Metric | Reported value | Configured minimum | Comparison |
|---|---:|---:|---|
| Faithfulness | 0.883 | 0.85 | PASS |
| Context precision | 0.6333333332768334 | 0.75 | FAIL |
| Context recall | 0.725 | 0.80 | FAIL |

The complete local report, retrieval rankings, benchmark input, checkpoint and evaluator version were not independently inspected or uploaded. The combined offline quality gate and regression comparison were not executed as part of this evidence entry. No retrieval score is inferred from older measurements. Two reported generative metrics are below policy, so the quality gate cannot be represented as passing. Do not lower thresholds to obtain a pass. Expanded generative measurement is owner-reported complete; full evidence validation, retrieval improvement and threshold calibration remain outstanding.

### Remaining operational work

The local Git HEAD was synchronized to the candidate, but `scripts/register-local-backup-schedule.ps1` repeatedly disappeared after restoration. The cause was not established; Defender checks showed no matching detection. Keep security software enabled and investigate the other installed security products before restoring or executing the file. The repository copy remains available. A manual local backup was reported successful; actual scheduled execution, encrypted off-site backup and production recovery remain unverified.

The operational checklist remains applicable, including external alerts, security assessment and penetration testing, production load and recovery, target-environment runtime verification, quality evidence and trusted promotion, independent documentation review and production backup/recovery. The historical 14-job PASS does not authorize a stable production release. Status remains RELEASE CANDIDATE.


## RAG quality experiments — 2027-01-01

PRs [#248](https://github.com/Tamas22-cell/ai-engineering-cloud-platform/pull/248) and [#249](https://github.com/Tamas22-cell/ai-engineering-cloud-platform/pull/249) are merged. The latter merge commit is `7f8b6c2e1012d633b4244c8bbd89a23fcbb10b75`. CI, Secret Scanning and Backend Container Runtime succeeded on each PR head. These are PR checks, not a fresh exact-main release gate.

The project owner ran three local 50-question public benchmark configurations, using Ollama nomic-embed-text embeddings, qwen2.5:7b generation and judge, RAGAS 0.4.4. The owner supplied combined offline gate output containing validated benchmark summaries for each configuration. The raw local files were not independently inspected or uploaded.

| Metric | Vector k=3 | Vector k=2 | Neural k=3 | Threshold |
|---|---:|---:|---:|---:|
| Retrieval recall | 1.0 | 0.98 | 1.0 | 0.80 |
| MRR | 0.99 | 0.99 | 0.99 | 0.70 |
| Faithfulness | 0.883 | 0.886 | 0.881667 | 0.85 |
| Context precision | 0.633333 | 0.61 | 0.59 | 0.75 |
| Context recall | 0.725 | 0.736333 | 0.758333 | 0.80 |

Each configuration meets three of five thresholds. All three report regression NOT_EVALUATED. Neural mode uses the optional local CPU CrossEncoder cross-encoder/ms-marco-MiniLM-L6-v2, downloaded snapshot `233902d25c440f23af6f7d6e94d2946bac0bee0a`; model weights were not independently verified. Its candidate pool is cosine-based, not the production hybrid SQL retrieval pool. No production settings, thresholds or promotion policy changed.

Owner-reported input SHA-256:
- Vector k=3: `7f6e78ae9b1e9174897871e10ceb0c9e74e641c2dc37d91f7b4f3eacf85f5d9d`.
- Vector k=2: `374cf4da843b04bbfe8491837362f469d419a2d2b8c1ba91af4fa079410cac23`.
- Neural k=3: `39ad74bcbe51b8667ddd2b23f5161442776183be6d3a46fb06d15fa085ab5378`.

### Targeted judge reliability observation

For the neural benchmark question "Which quantum algorithm solves the Max-Cut problem?", the first retrieved passage exactly matches the reference and explicitly identifies QAOA; the generated answer correctly identifies QAOA. Two other retrieved passages concern unrelated backend and blockchain topics. The owner repeated the RAGAS ContextPrecision metric on this unchanged row with the same local client and two judges:

- qwen2.5:7b: 0.0 (also 0.0 in the original neural report).
- qwen3:8b: 0.9999999999.

The first relevant passage being ranked first makes the latter result consistent with average precision for this example. This establishes a concrete judge disagreement and an apparent false-negative relevance judgment in the former configuration. It does not establish aggregate judge accuracy, repeatability, or a full benchmark pass. A future judge comparison should use identical frozen inputs, multiple independently labeled examples and predeclared criteria; changing judge identity is not a compatible strict regression comparison. Do not select a judge solely because it raises aggregate scores.

Decision: pause additional full benchmark runs for now. AI Quality remains partial; the quality thresholds, trusted promotion restrictions, operational audit and release approval remain unchanged. Prioritize backup scheduling and encrypted off-site recovery evidence. The historical December 31 release gate does not certify the newer main commits.
