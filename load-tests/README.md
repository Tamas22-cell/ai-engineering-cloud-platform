# Local reliability tests

Use only a disposable, healthy local Compose stack. Do not point load tests at hosted or shared systems without a separate approved test window and capacity budget.

## Health endpoint load tests

From the repository root with k6 installed:
```powershell
k6 run load-tests/baseline.js
k6 run load-tests/stress.js
```
The baseline checks liveness and PostgreSQL readiness. The stress test also checks Redis connectivity; HTTP 200 with a disconnected dependency is a failed check. Existing load stages and latency limits are unchanged, with separate thresholds for each probe. These are health-endpoint load tests, not AI inference benchmarks.

## Local chaos drill

PowerShell 7 and a running local Docker Compose backend, PostgreSQL and Redis are required.
```powershell
pwsh -File load-tests/chaos.ps1 -ConfirmLocalChaos
```
This deliberately interrupts local dependencies. The script refuses execution without the opt-in flag and rejects remote Docker endpoints. It checks healthy baseline, PostgreSQL HTTP 503 with liveness preserved, Redis disconnected status with liveness/readiness preserved, then polls for recovery and fails if the expected state is not reached. It attempts to restart any dependency it stopped even on failure. The reported elapsed time is per probe, not production RTO.

CI validates the script syntax and refusal guard, unit-tests health response checks and exercises the Redis health API with mocked failure/recovery. The actual local outage drill and full k6 load run are intentionally not started automatically. Production recovery remains unverified.
