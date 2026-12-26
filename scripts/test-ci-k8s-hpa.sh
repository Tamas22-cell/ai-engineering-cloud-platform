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
container["image"] = "python:3.12-alpine"
container.pop("envFrom", None)
container.pop("env", None)
container["command"] = ["/bin/sh", "-ec"]
container["args"] = ["""
mkdir -p /tmp/www/health
printf ok > /tmp/www/health/live
printf ready > /tmp/www/health/ready
(while [ ! -f /tmp/scale-up ]; do sleep 1; done; exec yes >/dev/null) &
echo $! > /tmp/load-pid
(
  while [ ! -f /tmp/memory-up ]; do sleep 1; done
  exec python -c '
import os, time
from pathlib import Path
blocks = []
for _ in range(128):
    if not os.path.exists("/tmp/memory-up"):
        raise SystemExit(1)
    block = bytearray(4 * 1024 * 1024)
    for offset in range(0, len(block), 4096):
        block[offset] = 1
    blocks.append(block)
    time.sleep(0.25)
Path("/tmp/memory-ready").touch()
while os.path.exists("/tmp/memory-up"):
    time.sleep(1)
'
) &
echo $! > /tmp/memory-pid
exec python -m http.server 8000 --bind 0.0.0.0 --directory /tmp/www
"""]
with open(backend_path, "w") as f:
    yaml.safe_dump_all(manifests, f)
PY
k apply -f "$work/metrics-server.yaml"
k -n kube-system rollout status deployment/metrics-server --timeout=120s
k wait --for=condition=Available apiservice/v1beta1.metrics.k8s.io --timeout=120s
k apply -f "$work/backend.yaml"
k rollout status deployment/ai-engineering-api --timeout=150s

# Inspect the actual Linux process security state in the isolated synthetic pod.
security_pod="$(k get pods -l app=ai-engineering-api -o jsonpath='{.items[0].metadata.name}')"
k exec "$security_pod" -- cat /proc/1/status > "$work/process-status.txt"
"$python" - "$work/process-status.txt" <<'PY'
import sys
from pathlib import Path

fields = dict(line.split(":", 1) for line in Path(sys.argv[1]).read_text().splitlines() if ":" in line)
assert fields["Uid"].split() == ["10001"] * 4, "Unexpected process UID"
assert fields["Gid"].split() == ["10001"] * 4, "Unexpected process GID"
assert fields["NoNewPrivs"].strip() == "1", "Privilege escalation is not blocked"
assert fields["Seccomp"].strip() == "2", "Seccomp filter is not active"
for name in ("CapEff", "CapPrm", "CapBnd"):
    assert int(fields[name].strip(), 16) == 0, f"Unexpected Linux capabilities: {name}"
print("CONTAINER SECURITY CONTEXT: PASS (synthetic workload)")
PY
k apply -f k8s/hpa.yaml -f k8s/pdb.yaml

# Wait for the real resource metrics API and HPA to observe the idle replica.
ready=false
for attempt in $(seq 1 36); do
  if k get hpa ai-engineering-api -o json > "$work/hpa.json" && "$python" - "$work/hpa.json" <<'PY'
import json, sys
s = json.load(open(sys.argv[1]))["status"]
active = any(c["type"] == "ScalingActive" and c["status"] == "True" for c in (s.get("conditions") or []))
cpu = next((m["resource"]["current"].get("averageUtilization") for m in (s.get("currentMetrics") or []) if m.get("type") == "Resource" and m["resource"]["name"] == "cpu"), None)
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
load_pod="$(k get pods -l app=ai-engineering-api -o jsonpath='{.items[0].metadata.name}')"
k exec "$load_pod" -- touch /tmp/scale-up
scaled=false
for attempt in $(seq 1 48); do
  k get hpa ai-engineering-api -o json > "$work/hpa.json"
  k get deployment ai-engineering-api -o json > "$work/deployment.json"
  if "$python" - "$work/hpa.json" "$work/deployment.json" "$start" <<'PY'
import json, sys, time
h = json.load(open(sys.argv[1]))
d = json.load(open(sys.argv[2]))
s = h["status"]
cpu = next((m["resource"]["current"].get("averageUtilization") for m in (s.get("currentMetrics") or []) if m.get("type") == "Resource" and m["resource"]["name"] == "cpu"), None)
desired = s.get("desiredReplicas", 0)
ready = d["status"].get("readyReplicas", 0)
active = any(c["type"] == "ScalingActive" and c["status"] == "True" for c in (s.get("conditions") or []))
if not (active and cpu is not None and cpu > 70 and 2 <= desired <= h["spec"]["maxReplicas"] and 2 <= ready <= h["spec"]["maxReplicas"]):
    sys.exit(1)
report = {
    "status": "scale_up_passed", "scope": "disposable_kind_synthetic_workload",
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

# Stop the synthetic CPU worker, not the HTTP service. Never set replicas manually.
# New replicas have no trigger file and remain idle throughout the drill.
k exec "$load_pod" -- sh -ec 'kill "$(cat /tmp/load-pid)"; rm -f /tmp/scale-up'
recovery_start="$(date +%s)"
recovered=false
# Worst case: HPA briefly reaches 5 replicas before fresh metrics reflect
# load removal. Allow 300s stabilization, four rate-limited reductions,
# controller/metrics sampling delays and pod termination/availability.
# This is a bounded CI observation budget, not a production policy change.
recovery_deadline=$((SECONDS + 900))
while (( SECONDS < recovery_deadline )); do
  k get hpa ai-engineering-api -o json > "$work/hpa.json"
  k get deployment ai-engineering-api -o json > "$work/deployment.json"
  if "$python" - "$work/hpa.json" "$work/deployment.json" "$recovery_start" <<'PY'
import json, sys, time
from pathlib import Path

h = json.load(open(sys.argv[1]))
d = json.load(open(sys.argv[2]))
s = h["status"]
metrics = {m["resource"]["name"]: m["resource"]["current"].get("averageUtilization")
           for m in (s.get("currentMetrics") or []) if m.get("type") == "Resource"}
active = any(c["type"] == "ScalingActive" and c["status"] == "True" for c in (s.get("conditions") or []))
minimum = h["spec"]["minReplicas"]
if not (
    active and all(metrics.get(k) is not None and metrics[k] < target
                   for k, target in (("cpu", 70), ("memory", 80)))
    and minimum == 1
    and s.get("currentReplicas") == s.get("desiredReplicas") == minimum
    and d["spec"]["replicas"] == minimum
    and all(d["status"].get(k, 0) == minimum
            for k in ("replicas", "readyReplicas", "availableReplicas"))
):
    sys.exit(1)
path = Path("k8s-hpa-results.json")
report = json.loads(path.read_text())
report.update({
    "status": "scale_down_passed",
    "scale_down_verified": True,
    "pdb_eviction_rejected": False,
    "final_replicas": minimum,
    "final_cpu_utilization_percent": metrics["cpu"],
    "final_memory_utilization_percent": metrics["memory"],
    "configured_scale_down_stabilization_seconds": h["spec"]["behavior"]["scaleDown"]["stabilizationWindowSeconds"],
    "load_removal_to_ready_minimum_seconds": int(time.time()) - int(sys.argv[3]),
})
path.write_text(json.dumps(report, indent=2))
print(json.dumps(report, indent=2))
PY
  then recovered=true; break; fi
  sleep 5
done
if [[ "$recovered" != true ]]; then
  k describe hpa ai-engineering-api
  k get pods -o wide
  echo "Automatic scale-down to a ready minimum replica not observed" >&2; exit 1
fi


# Independent memory-driven scale-up after the CPU drill has fully recovered.
# Keep the real dual-metric HPA and its production resource requests unchanged.
# Allocate and touch 512 MiB of anonymous memory in a persistent Python
# process, slowly enough to avoid a CPU-driven scaling event.
# Deployment/HPA replica counts can settle before terminating pods disappear.
# Wait for exactly one live Ready pod before starting the memory drill.
memory_pod=""
for attempt in $(seq 1 36); do
  k get pods -l app=ai-engineering-api -o json > "$work/memory-pods.json"
  if candidate="$("$python" - "$work/memory-pods.json" <<'PY'
import json, sys

pods = json.load(open(sys.argv[1]))["items"]
if len(pods) != 1:
    sys.exit(1)
pod = pods[0]
meta = pod["metadata"]
status = pod.get("status", {})
if (meta.get("deletionTimestamp") or status.get("phase") != "Running"
    or not any(c["type"] == "Ready" and c["status"] == "True"
               for c in status.get("conditions", []))):
    sys.exit(1)
print(meta["name"])
PY
  )"; then
    if k exec "$candidate" -- touch /tmp/memory-up; then
      memory_pod="$candidate"
      break
    fi
  fi
  sleep 5
done
if [[ -z "$memory_pod" ]]; then
  k get pods -o wide
  echo "No settled Ready pod available for memory load" >&2; exit 1
fi
memory_start="$(date +%s)"
memory_scaled=false
for attempt in $(seq 1 60); do
  k get hpa ai-engineering-api -o json > "$work/hpa.json"
  k get deployment ai-engineering-api -o json > "$work/deployment.json"
  if "$python" - "$work/hpa.json" "$work/deployment.json" "$memory_start" <<'PY'
import json, sys, time
from pathlib import Path

h = json.load(open(sys.argv[1]))
d = json.load(open(sys.argv[2]))
s = h["status"]
metrics = {m["resource"]["name"]: m["resource"]["current"].get("averageUtilization")
           for m in (s.get("currentMetrics") or []) if m.get("type") == "Resource"}
targets = {m["resource"]["name"]: m["resource"]["target"]["averageUtilization"]
           for m in h["spec"]["metrics"] if m.get("type") == "Resource"}
active = any(c["type"] == "ScalingActive" and c["status"] == "True" for c in (s.get("conditions") or []))
desired = s.get("desiredReplicas", 0)
ready = d["status"].get("readyReplicas", 0)
maximum = h["spec"]["maxReplicas"]
path = Path("k8s-hpa-results.json")
report = json.loads(path.read_text())
# Capture causal metric evidence before additional replicas dilute utilization.
if (active and metrics.get("cpu") is not None and metrics["cpu"] < targets["cpu"]
    and metrics.get("memory") is not None and metrics["memory"] > targets["memory"]
    and 2 <= desired <= maximum):
    report.update({
        "memory_scale_up_recommendation_observed": True,
        "memory_scale_up_observed_cpu_percent": metrics["cpu"],
        "memory_scale_up_observed_memory_percent": metrics["memory"],
        "memory_scale_up_cpu_target_percent": targets["cpu"],
        "memory_scale_up_memory_target_percent": targets["memory"],
        "memory_scale_up_desired_replicas": desired,
        "memory_scale_up_load_mib": 512,
    })
    path.write_text(json.dumps(report, indent=2))
if not (report.get("memory_scale_up_recommendation_observed") and active
        and 2 <= desired <= maximum and 2 <= ready <= maximum):
    sys.exit(1)
report.update({
    "status": "memory_scale_up_passed",
    "memory_scale_up_verified": True,
    "memory_scale_up_ready_replicas": ready,
    "memory_scale_up_elapsed_seconds": int(time.time()) - int(sys.argv[3]),
    "memory_scale_down_verified": False,
})
path.write_text(json.dumps(report, indent=2))
print(json.dumps(report, indent=2))
PY
  then memory_scaled=true; break; fi
  sleep 5
done
if [[ "$memory_scaled" != true ]]; then
  k describe hpa ai-engineering-api
  k get pods -o wide
  k top pods -l app=ai-engineering-api --containers || true
  k exec "$memory_pod" -- sh -ec 'grep VmRSS /proc/$(cat /tmp/memory-pid)/status' || true
  echo "Memory-driven ready scale-up with CPU below target not observed" >&2; exit 1
fi

memory_ready=false
for attempt in $(seq 1 36); do
  if k exec "$memory_pod" -- sh -ec 'test -f /tmp/memory-ready; grep VmRSS /proc/$(cat /tmp/memory-pid)/status'; then
    memory_ready=true; break
  fi
  sleep 2
done
if [[ "$memory_ready" != true ]]; then
  k logs "$memory_pod" --tail=30
  echo "Persistent memory allocation did not complete" >&2; exit 1
fi
k exec "$memory_pod" -- sh -ec 'awk "/VmRSS:/ { if (\$2 >= 480*1024) ok=1 } END { exit !ok }" /proc/$(cat /tmp/memory-pid)/status'
# Verify the HPA controller itself recorded a memory-driven rescale.
k get events --field-selector involvedObject.kind=HorizontalPodAutoscaler,involvedObject.name=ai-engineering-api,reason=SuccessfulRescale -o json > "$work/hpa-events.json"
"$python" - "$work/hpa-events.json" <<'PY'
import json, sys
from pathlib import Path
events = json.load(open(sys.argv[1]))["items"]
assert any("memory resource utilization" in e.get("message", "").lower() for e in events), "No memory-driven controller rescale event"
path = Path("k8s-hpa-results.json")
report = json.loads(path.read_text())
report["memory_controller_rescale_event_verified"] = True
path.write_text(json.dumps(report, indent=2))
PY

# Release only the synthetic RAM allocation; never manually set replicas.
# If the original pod disappeared, fail rather than attribute recovery to removal.
k exec "$memory_pod" -- rm -f /tmp/memory-up
memory_recovery_start="$(date +%s)"
memory_recovered=false
memory_deadline=$((SECONDS + 900))
while (( SECONDS < memory_deadline )); do
  k get hpa ai-engineering-api -o json > "$work/hpa.json"
  k get deployment ai-engineering-api -o json > "$work/deployment.json"
  if "$python" - "$work/hpa.json" "$work/deployment.json" "$memory_recovery_start" <<'PY'
import json, sys, time
from pathlib import Path

h = json.load(open(sys.argv[1]))
d = json.load(open(sys.argv[2]))
s = h["status"]
metrics = {m["resource"]["name"]: m["resource"]["current"].get("averageUtilization")
           for m in (s.get("currentMetrics") or []) if m.get("type") == "Resource"}
targets = {m["resource"]["name"]: m["resource"]["target"]["averageUtilization"]
           for m in h["spec"]["metrics"] if m.get("type") == "Resource"}
active = any(c["type"] == "ScalingActive" and c["status"] == "True" for c in (s.get("conditions") or []))
minimum = h["spec"]["minReplicas"]
if not (
    active and all(metrics.get(k) is not None and metrics[k] < targets[k]
                   for k in ("cpu", "memory"))
    and minimum == 1
    and s.get("currentReplicas") == s.get("desiredReplicas") == minimum
    and d["spec"]["replicas"] == minimum
    and all(d["status"].get(k, 0) == minimum
            for k in ("replicas", "readyReplicas", "availableReplicas"))
):
    sys.exit(1)
path = Path("k8s-hpa-results.json")
report = json.loads(path.read_text())
report.update({
    "status": "memory_scale_down_passed",
    "memory_scale_down_verified": True,
    "memory_final_replicas": minimum,
    "memory_final_cpu_percent": metrics["cpu"],
    "memory_final_utilization_percent": metrics["memory"],
    "memory_load_removal_to_ready_minimum_seconds": int(time.time()) - int(sys.argv[3]),
    "production_memory_scaling_verified": False,
})
path.write_text(json.dumps(report, indent=2))
print(json.dumps(report, indent=2))
PY
  then memory_recovered=true; break; fi
  sleep 5
done
if [[ "$memory_recovered" != true ]]; then
  k describe hpa ai-engineering-api
  k get pods -o wide
  echo "Automatic memory scale-down to a ready minimum replica not observed" >&2; exit 1
fi

# Check the actual policy/v1 eviction API after the controller returns to one replica.
# The sole synthetic Ready pod must not be voluntarily evictable.
budget_ready=false
for attempt in $(seq 1 24); do
  k get pdb ai-engineering-api-pdb -o json > "$work/pdb.json"
  k get pods -l app=ai-engineering-api -o json > "$work/pods.json"
  if "$python" - "$work/pdb.json" "$work/pods.json" "$work/eviction.json" <<'PY'
import json, sys

pdb = json.load(open(sys.argv[1]))
s = pdb.get("status", {})
pods = json.load(open(sys.argv[2]))["items"]
if not (
    pdb["spec"]["minAvailable"] == 1
    and s.get("observedGeneration") == pdb["metadata"]["generation"]
    and s.get("currentHealthy") == s.get("desiredHealthy") == s.get("expectedPods") == 1
    and s.get("disruptionsAllowed") == 0
    and len(pods) == 1
):
    sys.exit(1)
pod = pods[0]
meta = pod["metadata"]
if meta.get("deletionTimestamp") or not any(c["type"] == "Ready" and c["status"] == "True"
                                            for c in pod["status"].get("conditions", [])):
    sys.exit(1)
with open(sys.argv[3], "w") as f:
    json.dump({"apiVersion": "policy/v1", "kind": "Eviction",
               "metadata": {"name": meta["name"], "namespace": meta["namespace"]},
               "deleteOptions": {"preconditions": {"uid": meta["uid"]}}}, f)
PY
  then budget_ready=true; break; fi
  sleep 5
done
if [[ "$budget_ready" != true ]]; then
  k describe pdb ai-engineering-api-pdb
  echo "Expected settled disruption budget not observed" >&2; exit 1
fi

protected_pod="$("$python" -c 'import json,sys; print(json.load(open(sys.argv[1]))["metadata"]["name"])' "$work/eviction.json")"
if k create --raw "/api/v1/namespaces/default/pods/$protected_pod/eviction" -f "$work/eviction.json" > "$work/eviction-response.txt" 2>&1; then
  echo "Unexpected acceptance of eviction at minimum availability" >&2; exit 1
fi
# A generic transport or authorization error is not a successful protection test.
if ! grep -qi 'TooManyRequests' "$work/eviction-response.txt" || ! grep -qi 'disruption budget' "$work/eviction-response.txt"; then
  cat "$work/eviction-response.txt"
  echo "Expected PDB rejection was not returned" >&2; exit 1
fi
k get pod "$protected_pod" -o json > "$work/protected-pod.json"
"$python" - "$work/eviction.json" "$work/protected-pod.json" <<'PY'
import json, sys
from pathlib import Path

request = json.load(open(sys.argv[1]))
pod = json.load(open(sys.argv[2]))
assert pod["metadata"]["uid"] == request["deleteOptions"]["preconditions"]["uid"]
assert not pod["metadata"].get("deletionTimestamp")
assert any(c["type"] == "Ready" and c["status"] == "True" for c in pod["status"].get("conditions", []))
path = Path("k8s-hpa-results.json")
report = json.loads(path.read_text())
report.update({
    "status": "passed",
    "pdb_min_available": 1,
    "pdb_disruptions_allowed_at_minimum": 0,
    "pdb_eviction_rejected": True,
    "pdb_rejection_reason": "TooManyRequests",
    "original_pod_still_ready": True,
    "production_eviction_verified": False,
    "synthetic_container_security_verified": True,
})
path.write_text(json.dumps(report, indent=2))
print(json.dumps(report, indent=2))
PY
