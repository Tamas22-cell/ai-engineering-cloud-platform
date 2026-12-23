# Release candidate engineering handoff — 2026-12-23

**Status: release candidate; production approval pending.** Evidence baseline: main commit `ffbcd97784591bfde6e1ec2754e778640920c7d1`, before this documentation change. PR checks are historical engineering evidence, not release evidence for a newer main SHA.

## Eight-point workstream

| Workstream | Implementation evidence | Remaining operational work |
|---|---|---|
| Encrypted off-site backup | [#210](https://github.com/Tamas22-cell/ai-engineering-cloud-platform/pull/210), six offline S3 boundary tests | Select actual storage, credentials, key custody and verify retrieval |
| Scheduled backup | [#211](https://github.com/Tamas22-cell/ai-engineering-cloud-platform/pull/211), scheduler preview and guards | Register and observe actual schedule and retention |
| Non-root containers | [#212](https://github.com/Tamas22-cell/ai-engineering-cloud-platform/pull/212), actual image liveness and filesystem, UID/GID 10001, synthetic Kubernetes security | Rebuild and validate intended deployed images and volumes |
| CI efficiency | [#213](https://github.com/Tamas22-cell/ai-engineering-cloud-platform/pull/213), pip/npm download caches, npm ci, PR-only cancellation | Compare comparable warm-cache job durations; Docker layer cache deferred |
| Model inference load | [#214](https://github.com/Tamas22-cell/ai-engineering-cloud-platform/pull/214), 300 successful authenticated regression predictions | Representative hosted LLM/GPU/network workload, latency and cost baseline |
| Recovery objectives | [#215](https://github.com/Tamas22-cell/ai-engineering-cloud-platform/pull/215), verified encrypted fixture restore and post-backup row loss | Measure actual production RPO/RTO including off-site fetch, failover and service recovery |
| Release gate | [#216](https://github.com/Tamas22-cell/ai-engineering-cloud-platform/pull/216), six workflows and twelve required jobs, offline policy tests | Run all exact-main workflows, then manual gate; human approval |
| Documentation | This handoff and reconciled readiness audit | Independent review |

## Measured engineering evidence

MLOps CI run [51430560603](https://github.com/Tamas22-cell/ai-engineering-cloud-platform/actions/runs/51430560603): 100 requests per stage, authenticated in-process ASGI inference with PostgreSQL and verified drift writes. Zero failures in all three stages.

| Concurrency | Successful requests/s | P50 ms | P95 ms | P99 ms |
|---:|---:|---:|---:|---:|
| 1 | 145.175 | 6.401 | 8.980 | 18.318 |
| 4 | 178.727 | 20.238 | 35.917 | 63.442 |
| 8 | 141.950 | 46.955 | 104.913 | 132.618 |

DR CI run [51432231833](https://github.com/Tamas22-cell/ai-engineering-cloud-platform/actions/runs/51432231833): marker age upper bound 3.898 s; decrypt through verified restore 0.952 s; two committed fixture rows, one restored, one intentionally post-backup row not recovered. Source remained online. These are not production RPO/RTO measurements.

Backend image run [51423538003](https://github.com/Tamas22-cell/ai-engineering-cloud-platform/actions/runs/51423538003) verified UID/GID 10001, writable home/temp, non-writable application source, zero effective capabilities and actual HTTP liveness without external network access. Kubernetes run [51423538021](https://github.com/Tamas22-cell/ai-engineering-cloud-platform/actions/runs/51423538021) verified the synthetic security context and CPU scaling back to one replica with PDB protection.

## Operator acceptance checklist

The authoritative [production readiness audit](PRODUCTION_READINESS.md) retains 18 operational items and two release decisions. Do not mark them complete using these disposable tests.

1. Establish intended environment, authorized test scope and cost limits. Verify external alert delivery, calibrate production alert thresholds, perform final security assessment and independent penetration testing.
2. Run representative inference load, production performance baseline and full chaos recovery including Redis; verify runtime autoscaling, rollback and managed cluster where applicable.
3. Expand generative RAGAS evaluation, calibrate quality thresholds and establish trusted production model promotion enforcement.
4. Configure and observe actual backup scheduling, encrypted off-site storage, production restore and measured RPO/RTO. Do not expose keys or restore over live data.
5. Obtain independent documentation review. Freeze intended main SHA and follow [release gate v2](RELEASE_GATE_V2.md). Collect exact-SHA workflow evidence and dispatch the read-only release gate.
6. Record operational validation and explicit final production release approval before publishing a stable release.

No stable release is authorized by this document. No new paid service, external storage upload, production credentials, live outage or live inference load was initiated by the engineering workstream.
