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

The PDB requires at least one available pod during voluntary evictions. With one healthy replica, a node drain may block; arrange temporary redundancy and capacity before maintenance. This does not prevent involuntary outages, enforce multi-node placement, or provide high availability at one replica. HPA scale-down is not a PDB-controlled eviction. No live cluster was changed by these templates. CI validates schemas and uses a mocked Terraform provider to test the desired configuration; actual production autoscaling and rollback remain unverified. A separate disposable CI drill exercises CPU-driven scale-up and idle scale-down.

## Actual CPU-driven HPA scale-up in disposable CI

The Kubernetes validation job creates a fresh kind v0.31.0 / Kubernetes v1.35.0 cluster with an isolated kubeconfig on a GitHub-hosted runner. It installs Metrics Server v0.8.1 (the kubelet TLS exception is applied only inside that disposable cluster). The actual production manifest supplies the resource requests, health probes, rollout policy and selectors; the application image and secret configuration are replaced with a BusyBox HTTP fixture. The real HPA and PDB manifests are applied unchanged. The test verifies an idle one-replica baseline with live resource metrics, induces CPU activity in the fixture, and requires HPA desired replicas and actual ready replicas to increase within configured bounds with CPU utilization above target. It uploads a sanitized JSON report, then deletes the test cluster. No production cluster, database, inference provider, credentials or application deployment is used. This verifies CPU scale-up and idle scale-down mechanics only: memory-triggered scaling, real backend capacity, production PDB eviction and rollback are separate gates. The test adds GitHub Actions runner time and image downloads.

## Automatic idle scale-down

After successful CPU scale-up, the drill terminates only the synthetic CPU worker in the originally loaded pod, leaves HTTP probes healthy, and waits for the real HPA controller to return the deployment to exactly one available/ready replica with both resource metrics present and below target. The actual 300-second scale-down stabilization window and one-pod-per-minute policy remain unchanged; elapsed time is measured from load removal, not from the controller's last high recommendation. The drill does not manually change replica counts or shorten production policy timings. The JSON report distinguishes partial scale-up evidence from full success, and the CI timeout is extended to 22 minutes to accommodate stabilization. This is not a production availability or cost measurement. Additional runner usage applies.

## Actual PDB eviction protection at minimum replicas

After HPA returns to a single available replica, the disposable CI drill waits for the actual PDB controller to observe one healthy/desired/expected pod and zero allowed disruptions. It submits a policy/v1 eviction for that specific synthetic pod with a UID precondition, requires an explicit TooManyRequests disruption-budget rejection, and verifies that the same pod remains Ready and is not terminating. This is not a node-drain, failover or multi-replica eviction-allowance test. Neither production configuration nor availability thresholds are changed. The evidence report distinguishes scale-down success from complete success including the PDB check. Production eviction remains unverified.
