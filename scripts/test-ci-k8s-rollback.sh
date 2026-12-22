#!/usr/bin/env bash
set -euo pipefail

# Safety guard
if [[ "${GITHUB_ACTIONS:-}" != true ||
      "${CI_K8S_DRILL:-}" != disposable-kind-only ||
      "${RUNNER_ENVIRONMENT:-}" != github-hosted ]]; then
    echo "Refusing execution outside isolated CI"
    exit 1
fi

if [[ -n "${DOCKER_HOST:-}" || -n "${DOCKER_CONTEXT:-}" ]] ||
   [[ "$(docker context inspect --format '{{.Endpoints.docker.Host}}')" != unix:///var/run/docker.sock ]]; then
    echo "Refusing non-default Docker endpoint"
    exit 1
fi

kind="$RUNNER_TEMP/kind"
kubectl="$RUNNER_TEMP/kubectl"
cluster="ci-rollback-${GITHUB_RUN_ID}-${GITHUB_RUN_ATTEMPT}"

if "$kind" get clusters | grep -Fxq "$cluster"; then
    echo "Refusing to reuse existing cluster"
    exit 1
fi

work="$(mktemp -d)"
export KUBECONFIG="$work/kubeconfig"
export KIND_EXPERIMENTAL_PROVIDER=docker

k() {
    "$kubectl" --kubeconfig "$KUBECONFIG" \
        --context "kind-$cluster" \
        --request-timeout=150s "$@"
}

cleanup() {
    "$kind" delete cluster --name "$cluster" \
        --kubeconfig "$KUBECONFIG" || true
    rm -rf "$work"
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

"$kind" create cluster \
    --name "$cluster" \
    --kubeconfig "$KUBECONFIG" \
    --image kindest/node:v1.35.0@sha256:452d707d4862f52530247495d180205e029056831160e22870e37e3f6c1ac31f \
    --wait 120s

# Deploy healthy application
k apply -f - <<'YAML'
apiVersion: apps/v1
kind: Deployment
metadata:
  name: rollback-test
spec:
  replicas: 1
  revisionHistoryLimit: 3
  progressDeadlineSeconds: 60
  selector:
    matchLabels:
      app: rollback-test
  template:
    metadata:
      labels:
        app: rollback-test
        version: v1
    spec:
      containers:
        - name: app
          image: busybox:1.37.0
          command: ["/bin/sh", "-ec"]
          args: ["echo v1 > /tmp/ready; sleep 3600"]
          readinessProbe:
            exec:
              command: ["test", "-f", "/tmp/ready"]
            periodSeconds: 2
YAML

k rollout status deployment/rollback-test --timeout=120s

revision="$(k get deployment rollback-test \
    -o jsonpath='{.metadata.annotations.deployment\.kubernetes\.io/revision}')"

echo "Healthy revision: $revision"

# Inject deterministic deployment failure
k patch deployment rollback-test --type=strategic \
    -p '{"spec":{"template":{"metadata":{"labels":{"version":"v2"}},"spec":{"containers":[{"name":"app","args":["sleep 3600"]}]}}}}'

if k rollout status deployment/rollback-test --timeout=90s; then
    echo "ERROR: Broken deployment unexpectedly succeeded"
    exit 1
fi

reason="$(k get deployment rollback-test \
    -o jsonpath='{.status.conditions[?(@.type=="Progressing")].reason}')"

if [[ "$reason" != ProgressDeadlineExceeded ]]; then
    echo "ERROR: Expected rollout failure was not confirmed"
    exit 1
fi

echo "FAILED DEPLOYMENT: VERIFIED"

start="$(date +%s)"

# Restore previous healthy revision
k rollout undo deployment/rollback-test \
    --to-revision="$revision"

k rollout status deployment/rollback-test --timeout=120s

# Validate restored deployment instead of terminating pods
k wait --for=condition=Available \
    deployment/rollback-test --timeout=120s

k get deployment rollback-test -o json | python3 -c '
import json, sys

d = json.load(sys.stdin)
s = d["status"]

assert s["observedGeneration"] == d["metadata"]["generation"]
assert s.get("updatedReplicas", 0) == 1
assert s.get("readyReplicas", 0) == 1
assert s.get("availableReplicas", 0) == 1
assert d["spec"]["template"]["metadata"]["labels"]["version"] == "v1"

print("ROLLBACK DEPLOYMENT: PASS")
'

# Select only the restored healthy version
pod="$(k get pods \
    -l app=rollback-test,version=v1 \
    -o json | python3 -c '
import json, sys

pods = json.load(sys.stdin)["items"]

ready = [
    p["metadata"]["name"]
    for p in pods
    if not p["metadata"].get("deletionTimestamp")
    and any(
        c["type"] == "Ready" and c["status"] == "True"
        for c in p["status"].get("conditions", [])
    )
]

assert len(ready) == 1
print(ready[0])
')"

version="$(k exec "$pod" -- cat /tmp/ready)"

[[ "$version" == v1 ]]

elapsed=$(( $(date +%s) - start ))

# Generate test evidence
cat > k8s-rollback-results.json <<EOF
{
  "status": "passed",
  "scope": "disposable_kind_synthetic_workload",
  "failed_rollout_verified": true,
  "rollback_verified": true,
  "readiness_verified": true,
  "restored_version": "v1",
  "recovery_seconds": $elapsed,
  "production_rollback_verified": false
}
EOF

cat k8s-rollback-results.json

echo "KUBERNETES ROLLBACK: PASS"