#!/usr/bin/env bash
# Real HPA controller with a synthetic HTTP workload; never target existing clusters.
set -euo pipefail
if [[ "${GITHUB_ACTIONS:-}" != true || "${CI_K8S_DRILL:-}" != disposable-kind-only || "${RUNNER_ENVIRONMENT:-}" != github-hosted ]]; then
  echo "Refusing execution outside an explicitly opted-in GitHub-hosted CI runner" >&2
  exit 1
fi
if [[ -n "${DOCKER_HOST:-}" || -n "${DOCKER_CONTEXT:-}" ]] || [[ "$(docker context inspect --format '{{.Endpoints.docker.Host}}')" != unix:///var/run/docker.sock ]]; then
  echo "Refusing non-default Docker endpoint" >&2
  exit 1
fi
kind="$RUNNER_TEMP/kind"
kubectl="$RUNNER_TEMP/kubectl"
python="$RUNNER_TEMP/hpa-venv/bin/python"
cluster="ci-hpa-${GITHUB_RUN_ID}-${GITHUB_RUN_ATTEMPT}"
if "$kind" get clusters | grep -Fxq "$cluster"; then
  echo "Refusing to reuse an existing cluster" >&2
  exit 1
fi
work="$(mktemp -d)"
export KUBECONFIG="$work/kubeconfig"
export KIND_EXPERIMENTAL_PROVIDER=docker
k() { "$kubectl" --kubeconfig "$KUBECONFIG" --context "kind-$cluster" --request-timeout=20s "$@"; }
cleanup() {
  "$kind" delete cluster --name "$cluster" --kubeconfig "$KUBECONFIG" || true
  rm -rf "$work"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
"$kind" create cluster --name "$cluster" --kubeconfig "$KUBECONFIG" \
  --image kindest/node:v1.35.0@sha256:452d707d4862f52530247495d180205e029056831160e22870e37e3f6c1ac31f --wait 120s

# Only this freshly created cluster uses the test-only kubelet TLS exception.
curl -fsSL --retry 3 https://github.com/kubernetes-sigs/metrics-server/releases/download/v0.8.1/components.yaml -o "$work/metrics-server.yaml"
"$python" - "$work/metrics-server.yaml" "$work/backend.yaml" <<'PY'
import sys
import yaml

metrics_path, backend_path = sys.argv[1:]
with open(metrics_path) as f:
    metrics = list(yaml.safe_load_all(f))
server = next(d for d in metrics if d and d.get("kind") == "Deployment" and d["metadata"]["name"] == "metrics-server")
server["spec"]["template"]["spec"]["containers"][0]["args"].append("--kubelet-insecure-tls")
with open(metrics_path, "w") as f:
    yaml.safe_dump_all(metrics, f)

with open("k8s/backend.yaml", encoding="utf-8-sig") as f:
    manifests = list(yaml.safe_load_all(f))
deployment = next(d for d in manifests if d["kind"] == "Deployment")
container = deployment["spec"]["template"]["spec"]["containers"][0]
assert container["name"] == "api"
# Keep the real resource requests/limits, probes, selectors and rollout policy.
# Replace only the application image, process and production configuration.
container["image"] = "busybox:1.37.0"
container.pop("envFrom", None)
container.pop("env", None)
container["command"] = ["/bin/sh", "-ec"]
container["args"] = ["""
mkdir -p /tmp/www/health
printf ok > /tmp/www/health/live
printf ready > /tmp/www/health/ready
(while [ ! -f /tmp/scale-up ]; do sleep 1; done; exec yes >/dev/null) &
exec httpd -f -p 8000 -h /tmp/www
"""]
with open(backend_path, "w") as f:
    yaml.safe_dump_all(manifests, f)
PY
k apply -f "$work/metrics-server.yaml"
k -n kube-system rollout status deployment/metrics-server --timeout=120s
k wait --for=condition=Available apiservice/v1beta1.metrics.k8s.io --timeout=120s
k apply -f "$work/backend.yaml"
k rollout status deployment/ai-engineering-api --timeout=150s
k apply -f k8s/hpa.yaml -f k8s/pdb.yaml

# Wait for the real resource metrics API and HPA to observe the idle replica.
ready=false
for attempt in $(seq 1 36); do
  if k get hpa ai-engineering-api -o json > "$work/hpa.json" && "$python" - "$work/hpa.json" <<'PY'
import json, sys
s = json.load(open(sys.argv[1]))["status"]
active = any(c["type"] == "ScalingActive" and c["status"] == "True" for c in s.get("conditions", []))
cpu = next((m["resource"]["current"].get("averageUtilization") for m in s.get("currentMetrics", []) if m.get("type") == "Resource" and m["resource"]["name"] == "cpu"), None)
sys.exit(0 if active and cpu is not None and cpu < 70 and s.get("currentReplicas") == 1 and s.get("desiredReplicas") == 1 else 1)
PY
  then ready=true; break; fi
  sleep 5
done
if [[ "$ready" != true ]]; then
  k describe hpa ai-engineering-api
  echo "Healthy idle HPA baseline not observed" >&2; exit 1
fi

start="$(date +%s)"
k exec deployment/ai-engineering-api -- touch /tmp/scale-up
scaled=false
for attempt in $(seq 1 48); do
  k get hpa ai-engineering-api -o json > "$work/hpa.json"
  k get deployment ai-engineering-api -o json > "$work/deployment.json"
  if "$python" - "$work/hpa.json" "$work/deployment.json" "$start" <<'PY'
import json, sys, time
h = json.load(open(sys.argv[1]))
d = json.load(open(sys.argv[2]))
s = h["status"]
cpu = next((m["resource"]["current"].get("averageUtilization") for m in s.get("currentMetrics", []) if m.get("type") == "Resource" and m["resource"]["name"] == "cpu"), None)
desired = s.get("desiredReplicas", 0)
ready = d["status"].get("readyReplicas", 0)
active = any(c["type"] == "ScalingActive" and c["status"] == "True" for c in s.get("conditions", []))
if not (active and cpu is not None and cpu > 70 and 2 <= desired <= h["spec"]["maxReplicas"] and 2 <= ready <= h["spec"]["maxReplicas"]):
    sys.exit(1)
report = {
    "status": "passed", "scope": "disposable_kind_synthetic_workload",
    "idle_replicas": 1, "observed_cpu_utilization_percent": cpu,
    "desired_replicas": desired, "ready_replicas": ready,
    "configured_min_replicas": h["spec"]["minReplicas"],
    "configured_max_replicas": h["spec"]["maxReplicas"],
    "elapsed_seconds": int(time.time()) - int(sys.argv[3]),
    "actual_hpa_controller_scale_up": True,
    "scale_down_verified": False, "production_scaling_verified": False,
}
with open("k8s-hpa-results.json", "w") as f:
    json.dump(report, f, indent=2)
print(json.dumps(report, indent=2))
PY
  then scaled=true; break; fi
  sleep 5
done
if [[ "$scaled" != true ]]; then
  k describe hpa ai-engineering-api
  k get pods -o wide
  echo "Metrics-driven ready scale-up not observed" >&2; exit 1
fi
