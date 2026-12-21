# Kubernetes backend deployment template

This is an **unapplied template**, not a production deployment. It targets an existing Kubernetes cluster and external PostgreSQL/Redis services.

1. Build and publish the backend image from `backend/Dockerfile` to a registry accessible by the cluster.
2. Replace `REPLACE_OWNER` and `REPLACE_TAG` in `backend.yaml` with the actual image reference.
3. Create a Kubernetes Secret named `ai-engineering-api-secrets` in the target namespace, containing the required backend configuration, including `DATABASE_URL`, `REDIS_URL` and `SECRET_KEY`. Never commit secrets.
4. Apply the manifest: `kubectl apply -f k8s/backend.yaml`.
5. Check: `kubectl rollout status deployment/ai-engineering-api`.

The backend container uses port 8000, and probes call `/health/live` and `/health/ready`. Database migrations must be managed separately before production rollout. The frontend, ingress, TLS, persistent storage and production security hardening are not included.

The existing Vercel/Render deployment is unchanged.

## Autoscaling and availability

The optional HPA uses CPU and memory utilization relative to container requests (70% CPU and 80% memory), with 1–5 replicas, a 30-second scale-up stabilization window and a 300-second scale-down window. Metrics Server or another compatible resource-metrics API must be installed and healthy. These limits are starting values, not production capacity measurements. Confirm database connection capacity and provider quotas before increasing replica limits.

After the deployment is ready, use either the Kubernetes manifests or Terraform, never both to manage the same resources. For the manifest path:

```powershell
kubectl apply -f k8s/hpa.yaml
kubectl apply -f k8s/pdb.yaml
kubectl get hpa,pdb
kubectl describe hpa ai-engineering-api
```

The manifests omit Deployment replicas so routine reapplication does not continually reset HPA scaling. Migrating an existing client-side-applied manifest that previously specified replicas can cause a one-time default replica reset; review the migration and current replica count before applying. Terraform already ignores HPA-managed replica changes.

The PDB requires at least one available pod during voluntary evictions. With one healthy replica, a node drain may block; arrange temporary redundancy and capacity before maintenance. This does not prevent involuntary outages, enforce multi-node placement, or provide high availability at one replica. HPA scale-down is not a PDB-controlled eviction. No live cluster was changed by these templates. CI validates schemas and uses a mocked Terraform provider to test the desired configuration; actual metrics-driven autoscaling and rollback remain unverified.
