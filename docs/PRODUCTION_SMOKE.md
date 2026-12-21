# Public production smoke check

Run the **Production smoke (read-only)** workflow manually on main, or from the repository root with Node.js 22:

```sh
node --test frontend/tests/productionSmoke.test.mjs
node load-tests/production-smoke.mjs
```

Four sequential anonymous GET requests target the fixed public Vercel production origin. The check validates liveness, PostgreSQL readiness, Redis connectivity and rejection of unauthenticated agent metrics with HTTP 401 and no-store caching. It does not sign in, submit jobs, invoke a model, send external alerts or run load tests. No credentials are required. No redirects or retries are allowed; each request has a 15-second timeout. The report records only timestamp, status, elapsed time and a fixed result category, not response bodies or exception details.

A failure is actionable evidence to investigate, not automatic permission to change the deployment. A successful result is a point-in-time public contract check, not an authenticated administrator test, production uptime, Langfuse delivery, production alert calibration or a complete operational audit. The workflow is intentionally manual and does not change existing CI release checks. Record successful run evidence separately before changing the readiness checklist.
