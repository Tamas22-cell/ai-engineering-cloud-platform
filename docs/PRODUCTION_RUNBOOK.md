# AI Engineering Cloud Platform - Operations Runbook

## 1. Environment

Hosted services:
- Frontend: Vercel
- Backend: Render

Local infrastructure:
- Docker Compose
- Docker Desktop Kubernetes
- PostgreSQL / pgvector
- Redis
- Prometheus, Grafana and Alertmanager

## 2. Local Service Startup

```powershell
docker compose up -d --build
docker compose ps
docker compose logs --tail=100 backend
```

The development Compose configuration must not be used
unchanged as a public production deployment.

## 3. Health Checks

```powershell
Invoke-RestMethod http://localhost:8000/health/live
Invoke-RestMethod http://localhost:8000/health/ready
Invoke-RestMethod http://localhost:8000/health/integrations
```

Hosted health endpoints:

- https://ai-engineering-cloud-platform.vercel.app/backend/health/live
- https://ai-engineering-cloud-platform.vercel.app/backend/health/ready
- https://ai-engineering-cloud-platform.vercel.app/backend/health/integrations

## 4. Monitoring

Start the configured local monitoring stack:

```powershell
docker compose -p ai-cloud-monitoring -f docker-compose.monitoring.yml up -d
```

Dashboards:

- Prometheus: http://127.0.0.1:9090
- Grafana: http://127.0.0.1:3030
- Alertmanager: http://127.0.0.1:9093

Verify network, volume and metrics token configuration first.

Monitor:

- HTTP error rate
- P95 latency
- CPU and memory consumption
- Backend availability
- Database connectivity

## 5. Kubernetes Diagnostics

Local Docker Desktop environment only:

```powershell
kubectl --context docker-desktop -n default get pods
kubectl --context docker-desktop -n default get deployments
kubectl --context docker-desktop -n default get hpa
kubectl --context docker-desktop -n default get pdb
kubectl --context docker-desktop -n default get events --sort-by=.metadata.creationTimestamp
kubectl --context docker-desktop -n default logs deployment/ai-engineering-api --tail=100
```

HPA requires a functioning Kubernetes Metrics Server.

## 6. Deployment and Rollback

Confirm the target environment, image, database migration
compatibility and previous deployment revision.

Local deployment automation:

```powershell
.\scripts\deploy-k8s.ps1 -Image ai-engineering-api:local
```

Use only after building the intended image.
Prefer immutable image tags for repeatable rollbacks.

Inspect rollout history:

```powershell
kubectl --context docker-desktop -n default rollout history deployment/ai-engineering-api
```

For hosted services, use the Render and Vercel deployment
history to select a previously verified deployment.

Database rollback requires a separate recovery decision.

## 7. Troubleshooting

Backend unavailable:
- Inspect service health and application logs.
- Verify PostgreSQL and Redis connectivity.
- Check deployment history and recent changes.

AI provider failure:
- Inspect provider configuration and circuit breaker status.
- Check provider availability, timeouts and rate limits.
- Do not expose credentials in logs or incident reports.

High latency:
- Inspect Grafana P95 latency.
- Check CPU, RAM, database and upstream providers.
- Review recent deployment changes.

## 8. Security Operations

- Never commit credentials or tokens.
- Verify JWT and RBAC enforcement.
- Rotate compromised credentials.
- Review dependency and secret scanning results.
- Restrict administrative operations.

## 9. CI/CD Verification

```powershell
gh run list --limit 10
gh pr list
```

Require successful CI checks before merging changes.

## 10. Operational Limitations

This runbook documents implemented components.
It is not proof of production readiness.

External alert delivery, load testing, HPA behavior,
rollback drills and production recovery remain subject
to verification.
