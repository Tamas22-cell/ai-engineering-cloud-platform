# Public production smoke check

The **Production smoke (read-only)** workflow is scheduled daily at 05:17 UTC (06:17 CET / 07:17 CEST in Budapest). GitHub may delay scheduled runs. Manual execution on main remains available, as does local execution from the repository root with Node.js 22:

```sh
node --test frontend/tests/productionSmoke.test.mjs
node load-tests/production-smoke.mjs
```

Four sequential anonymous GET requests target the fixed public Vercel production origin. The check validates liveness, PostgreSQL readiness, Redis connectivity and rejection of unauthenticated agent metrics with HTTP 401 and no-store caching. It does not sign in, submit jobs, invoke a model, send external alerts or run load tests. No credentials are required. No redirects or retries are allowed; each request has a 15-second timeout. The report records only timestamp, status, elapsed time and a fixed result category, not response bodies or exception details.

A failure is actionable evidence to investigate, not automatic permission to change the deployment. A successful result is a point-in-time public contract check, not an authenticated administrator test, production uptime, Langfuse delivery, production alert calibration or a complete operational audit. The workflow uses a shared concurrency group, retains sanitized report artifacts for 14 days and does not change existing CI release checks. Daily execution adds GitHub Actions runner usage (four anonymous GET requests per successful check, no inference calls); account quotas and hosting usage still apply. The schedule can be disabled in GitHub Actions. It is not a continuous availability monitor, external notification channel or production alert threshold calibration. Record successful run evidence separately before changing the readiness checklist.

## Verified manual execution (2026-12-21)

[Run 50862260272](https://github.com/Tamas22-cell/ai-engineering-cloud-platform/actions/runs/50862260272) succeeded at commit `8b5180a` with all four public contracts passing: liveness 200 (357 ms), PostgreSQL readiness 200 (617 ms), Redis connectivity 200 (432 ms), anonymous agent metrics rejected with 401 and no-store (201 ms). These are single runner-to-production request timings, not percentiles or SLOs. Scheduled execution and authenticated administrator access remain to be verified separately.
