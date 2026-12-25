# AI Cloud Monitoring

## Stack
- Prometheus 3.5.0
- Grafana 12.3.0
- Alertmanager 0.28.1

## Local endpoints
- Prometheus: http://127.0.0.1:9090
- Grafana: http://127.0.0.1:3030
- Alertmanager: http://127.0.0.1:9093

## Metrics
- P95 latency
- Request rate
- HTTP 5xx error rate
- Process CPU usage
- Process RAM usage
- Backend availability

## Alerts
- BackendDown
- HighCPU
- HighRAM
- HighP95Latency
- HighHTTPErrorRate

## Start existing installation
docker compose -p ai-cloud-monitoring -f docker-compose.monitoring.yml up -d

## Tests
python -m pytest backend/tests/test_prometheus_metrics.py -v

## Security and limitations
- Authenticated metrics endpoint
- Local monitoring ports
- Persistent Docker volumes
- Automatic Grafana provisioning
- External network, volumes and token configuration required
- External notification delivery not configured
- Alert thresholds require production calibration

## CI monitoring checks
The existing Docker Compose validation job checks monitoring Compose syntax, Prometheus configuration syntax, PromQL rules and Alertmanager configuration with the pinned monitoring images. The `alerts.test.yml` fixtures exercise backend outage timing, healthy traffic, sustained HTTP 5xx and idle traffic. These are synthetic CI tests, not evidence of production alert delivery or threshold calibration. No real metrics token or external notification receiver is needed for these checks.

## Real local alert delivery drill (CI only)
The disposable GitHub Actions test `scripts/test-ci-monitoring-delivery.py` starts the pinned Prometheus and Alertmanager images and a synthetic authenticated metrics endpoint/HTTP receiver on a unique internal Docker network. No ports are published, production volumes reused or external notifications sent. It keeps the actual BackendDown rule and 1-minute hold, shortens test scrape/evaluation/grouping intervals, verifies healthy scrape, simulated 503, firing notification and recovered/resolved notification, and records timing in a JSON artifact. Additional promtool fixtures cover CPU, RAM and P95 alerts. These do not calibrate production thresholds or prove delivery to an external channel. The existing default local receiver is unchanged. For real external delivery, an operator must choose an approved destination, configure secrets outside Git, confirm payload privacy and verify a single controlled firing/resolved test on the intended environment. Never send a real outage or modify production thresholds to trigger a test.

## Optional external webhook (disabled by default)

`docker-compose.monitoring.webhook.yml` is an explicit overlay; do not include it in normal startup. It replaces only the Alertmanager configuration mount and adds a read-only secret file containing an approved HTTPS URL. The generic receiver must accept Alertmanager JSON (a native Slack/Discord/Telegram endpoint is not automatically compatible). Critical and warning alerts for the application, including the aggregated HTTP and P95 rules without a job label, go to this receiver; other alerts stay local. Firing and resolved events are delivered, redirects disabled, certificate verification enabled. Labels and annotations may disclose infrastructure details: review the destination, data access, retention, payload and possible charges first.

Create the URL file manually in an access-restricted local directory outside the repository and cloud-sync folders; make it readable by the Alertmanager container account without granting broad access. Never put the URL in Git, chat, shell history, CI secrets output or dashboard screenshots. Set only the path and run the offline preflight (PowerShell example; substitute your actual secure path):

```powershell
$env:ALERTMANAGER_WEBHOOK_URL_FILE = 'D:\\SecureMonitoring\\webhook-url.txt'
python scripts/check-alert-webhook.py
if ($LASTEXITCODE -ne 0) { throw 'Webhook preflight failed' }
docker compose -p ai-cloud-monitoring -f docker-compose.monitoring.yml -f docker-compose.monitoring.webhook.yml config --quiet
```

Only after destination approval, confirm the existing monitoring project, network and persistent volumes, then explicitly recreate Alertmanager alone:

```powershell
docker compose -p ai-cloud-monitoring -f docker-compose.monitoring.yml -f docker-compose.monitoring.webhook.yml up -d --no-deps alertmanager
```

This can immediately deliver existing active alerts. Verify one synthetic firing/resolved event on a non-production test environment or approved receiver without deliberately interrupting production. Check receiver delivery logs; do not paste secret-bearing logs. To disable external delivery, recreate Alertmanager with only the base file:

```powershell
docker compose -p ai-cloud-monitoring -f docker-compose.monitoring.yml up -d --no-deps --force-recreate alertmanager
```

The offline script checks file location, size and basic HTTPS URL syntax; it does not authenticate the destination, verify filesystem ACLs or TLS/network access, and is not enforced by Compose if bypassed. The operator must run it before enabling or changing the secret file. The CI drill uses the real optional configuration with an isolated HTTP fixture and shorter grouping intervals; no external endpoint is contacted. External delivery, operational setup and production calibration are not marked complete.

## Threshold calibration evidence (read-only)

Collect a representative 24–168 hour observation window from the intended monitoring installation with `python scripts/monitoring-calibration.py --hours 24`. The helper uses only loopback Prometheus GET range queries, does not send notifications or modify rules, and outputs aggregate JSON without instance labels. It reports missing/down samples, maximum observed process CPU as percent of one core (not total host capacity), maximum process RSS across scraped instances, aggregate P95 and HTTP 5xx fraction, observed median/P95/max and counts strictly above each existing threshold. It samples every minute; exceedance samples are not alert counts or exact sustained-breach durations. HTTP review requires healthy observations with at least 0.1 requests/sec in the preceding 5-minute rate (review heuristic, not a new alert rule). Missing/nonfinite samples do not become zero. Baseline availability requires at least 100 valid samples, 95% eligible metric coverage, 95% healthy samples across the full observation window (missing and down samples count against this requirement), and 95% healthy traffic-series coverage for HTTP. This is descriptive evidence, not proof of representative traffic, SLO compliance or a recommended new threshold. P95 of sampled P95 values is not global request-level P95. The current scrape config targets the local backend; confirm the intended environment and representative workload. Inspect Grafana trends, capacity, incidents, SLOs and hold durations before proposing any changes. Rules remain unchanged. Production calibration requires operator approval and observed evidence. CI uses deterministic fixtures, not production metrics.

## PostgreSQL pool observability

The existing authenticated /metrics endpoint exposes ai_cloud_db_pool_checked_out, ai_cloud_db_pool_idle, ai_cloud_db_pool_overflow and ai_cloud_db_pool_capacity. Collection reads SQLAlchemy's process-local counters without querying PostgreSQL. Grafana adds connection counts and checked-out / configured maximum utilization, per scraped instance. Overflow is a subset/overlap, not an extra count to add to idle and checked-out. Negative overflow while the base pool fills is displayed as zero. Idle connections may be stale until checkout; these metrics are not a database health check. For multiple workers behind one scrape target a scrape represents the worker that answered, not the total; use distinct worker targets or a separately designed multiprocess collector. No new alert threshold is enabled until capacity and representative traffic are measured. CI checks the authenticated scrape before/during/after a real disposable database checkout; no production scrape or new service is required.

## Database query timing and alert review

The existing authenticated metrics endpoint exposes a cursor-execution histogram with fixed success/error labels. It does not collect query text, bind parameters, user IDs or connection strings. P95 of successful executions and outcome rates are available in two additional Grafana panels. Timings include driver execution/round-trip, not pool acquisition, complete transactions, ORM work, commits, or all connection failures. Error events without an execution context are not counted. Scraping does not execute SQL. The disposable dependency CI drill checks a real SQL error followed by a successful query and verifies both counters. No new active alert threshold has been selected: first measure representative pool utilization, successful query P95 and error rates, alongside CPU/RAM and application latency. Review sustained saturation and workload requirements before enabling database-specific alerts. Do not equate synthetic SQL error evidence with production reliability or performance.

## Alert routing contract verification

CI now runs the pinned Alertmanager amtool routing evaluator with networking disabled against the default and opt-in configurations. Positive cases cover all five application alert names, including the two aggregates that omit the job label. Negative cases cover unrelated jobs, informational severity and an unknown jobless alert. The aggregate fallback requires an absent or empty job label, so same-named alerts explicitly belonging to another job stay local. The original job-scoped route, default local receiver and thresholds are unchanged. Jobless aggregate names are reserved for these application rules; this is not source authentication. No real destination, notification, or production configuration change is involved. External delivery still requires operator approval and a controlled delivery test.

## Gap-aware threshold review

The calibration report additionally records the healthy fraction of the full observation window, the number of above-threshold sample runs and the longest consecutive above-threshold sample count. Missing or invalid metrics, downtime, ineligible HTTP traffic and values equal to or below the threshold break a run. At least 95% of the full window must be healthy before any metric is marked baseline_available; valid up=0 samples do not qualify. These are sampled observations, not Alertmanager firing counts, continuous breach durations, availability SLOs or proof that a workload is representative. The one-minute observation step cannot reproduce the live rule evaluation cadence. CI fixtures cover gaps, downtime, idle traffic and strict threshold comparisons. No rule or threshold changes, production telemetry collection or automated calibration approval are introduced.

## Strict calibration evidence (2026-12-23)

The local calibration reader rejects ambiguous JSON keys, malformed matrix/sample shapes, non-string Prometheus values, warnings or informational annotations and invalid observation windows. Nonfinite numeric strings count as missing data; boolean health values cannot certify a healthy sample. The median avoids overflow for large finite measurements. Eight additional offline test methods exercise these boundaries. Existing thresholds, external webhook routing and alert delivery configuration remain unchanged. No production telemetry or calibration approval is implied.

## Missing scrape target detection

BackendDown also detects the complete absence of the expected application job's up series, after the existing one-minute hold. A missing-job alert carries the job label without an instance label; failed individual targets continue to carry their instance labels. A healthy return resolves the missing-job alert. A single missing replica is not detected if other targets for the job still exist; separate expected-replica inventory is needed for that case. Startup or intentional removal of the expected job can trigger this rule. The existing opt-in webhook routing already matches its job and severity. Synthetic rule tests exercise absent and stale series, healthy recovery and partial scrape failure; external delivery and production calibration are still unverified.
