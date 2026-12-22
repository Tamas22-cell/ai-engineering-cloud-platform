# Public production smoke check

The **Production smoke (read-only)** workflow is scheduled daily at 05:17 UTC (06:17 CET / 07:17 CEST in Budapest). GitHub may delay scheduled runs. Changes to the smoke workflow, probe implementation or its tests on main also trigger a verification run. Manual execution on main remains available, as does local execution from the repository root with Node.js 22:

```sh
node --test frontend/tests/productionSmoke.test.mjs
node load-tests/production-smoke.mjs
```

Four sequential anonymous GET checks target the fixed public Vercel production origin. The check validates liveness, PostgreSQL readiness, Redis connectivity and rejection of unauthenticated agent metrics with HTTP 401 and no-store caching. It does not sign in, submit jobs, invoke a model, send external alerts or run load tests. No credentials are required. Redirects are rejected; each request has a 15-second timeout. Because the free Render backend can start slowly after inactivity, only liveness retries timeouts or selected gateway failures, at most six attempts with a 3-second delay (105 seconds maximum request/wait budget). Explicit unhealthy application responses and database, Redis and authorization checks are not retried. Persistent failures still fail the run. The report records sanitized status, elapsed time, fixed result categories, each attempt, and whether liveness recovered; no response bodies or exception details.

A failure is actionable evidence to investigate, not automatic permission to change the deployment. A successful result is a point-in-time public contract check, not an authenticated administrator test, production uptime, Langfuse delivery, production alert calibration or a complete operational audit. The workflow uses a shared concurrency group, retains sanitized report artifacts for 14 days and does not change existing CI release checks. Daily execution adds GitHub Actions runner usage (four anonymous GET requests on a warm successful run, at most nine total requests, no inference calls); account quotas and hosting usage still apply. The schedule can be disabled in GitHub Actions. It is not a continuous availability monitor, external notification channel or production alert threshold calibration. Record successful run evidence separately before changing the readiness checklist.

## Verified manual execution (2026-12-21)

[Run 50862260272](https://github.com/Tamas22-cell/ai-engineering-cloud-platform/actions/runs/50862260272) succeeded at commit `8b5180a` with all four public contracts passing: liveness 200 (357 ms), PostgreSQL readiness 200 (617 ms), Redis connectivity 200 (432 ms), anonymous agent metrics rejected with 401 and no-store (201 ms). These are single runner-to-production request timings, not percentiles or SLOs. Scheduled execution and authenticated administrator access remain to be verified separately.

## Cold-start recovery verified (2026-12-22)

[Main push run 51067941618](https://github.com/Tamas22-cell/ai-engineering-cloud-platform/actions/runs/51067941618) at commit `abf2b34` recorded three liveness timeouts followed by successful liveness on the fourth attempt (58.2 s total). PostgreSQL and Redis then returned HTTP 200 with the expected contracts; the anonymous agent-metrics request returned HTTP 401 with the expected cache protection. This is measured, point-in-time recovery evidence, not an uptime guarantee.

The DevOps dashboard's **Production smoke · public contracts** card reads the latest main-branch smoke workflow via a same-origin API. It displays the latest status, run date, commit, event and a direct GitHub link; a success also requires the actual public-contracts job and endpoint-check step to have succeeded. Pending, failed, missing and unavailable results cannot show a new green pass. Results older than 48 hours are labeled stale. The card does not replace live health probes or the exact-current-commit release gate.
