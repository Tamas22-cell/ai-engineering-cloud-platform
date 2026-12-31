"""Fail-closed, read-only release evidence verification for one main SHA."""
import json
import os
import re
import subprocess
import sys
from urllib.parse import urlencode

REQUIRED = {
    "ci.yml": {
        "backend": ("Exercise real MLOps training and model lifecycle",),
        "frontend": (),
        "docker-compose-validation": (
            "Exercise actual production Compose database authentication",
            "Exercise actual Prometheus alert firing and resolved delivery",
            "Exercise PostgreSQL backup and isolated restore",
        ),
        "windows-dev-preflight": ("Validate Windows PowerShell 5.1 preflight guards",),
        "kubernetes-validation": (), "terraform-validation": (),
        "security-audit": (), "ai-quality-validation": (),
    },
    "secret-scanning.yml": {"gitleaks": ("Scan repository for secrets",)},
    "kubernetes-runtime.yml": {
        "kubernetes-runtime": ("Exercise actual CPU and memory HPA scaling and PDB eviction protection",)
    },
    "kubernetes-rollback.yml": {
        "kubernetes-rollback": ("Exercise Kubernetes rollback",)
    },
    "disaster-recovery.yml": {
        "backup-restore-validation": (
            "Validate encrypted archive round-trip",
            "Validate off-site upload boundary (offline)",
            "Validate backup scheduler preview",
            "Validate backup and restore",
        ),
        "windows-scheduler-validation": (
            "Validate Windows PowerShell 5.1 scheduler preview and guards",
            "Parse backup runner under Windows PowerShell 5.1",
        ),
    },
    "backend-container-runtime.yml": {
        "backend-nonroot": (
            "Build actual backend image",
            "Verify image default identity and actual API liveness",
        )
    },
}
EVENTS = {"push", "workflow_dispatch", "schedule"}


class EvidenceError(Exception):
    pass


def latest_run(runs, sha):
    eligible = [
        r for r in runs
        if r.get("head_sha") == sha and r.get("head_branch") == "main"
        and r.get("event") in EVENTS
    ]
    if not eligible:
        raise EvidenceError("No matching main workflow run")
    # Do not silently fall back to an older successful run.
    run = max(eligible, key=lambda r: (r["created_at"], r["id"]))
    if run.get("status") != "completed" or run.get("conclusion") != "success":
        raise EvidenceError(
            f"Latest run {run['id']} is {run.get('status')}/{run.get('conclusion')}"
        )
    return run


def verify_jobs(jobs, required):
    for name, steps in required.items():
        matches = [j for j in jobs if j.get("name") == name]
        if len(matches) != 1:
            raise EvidenceError(f"Expected exactly one job: {name}")
        job = matches[0]
        if job.get("status") != "completed" or job.get("conclusion") != "success":
            raise EvidenceError(f"Required job did not pass: {name}")
        for step_name in steps:
            matches = [s for s in job.get("steps", []) if s.get("name") == step_name]
            if len(matches) != 1 or matches[0].get("status") != "completed" or matches[0].get("conclusion") != "success":
                raise EvidenceError(f"Required step did not pass: {name}/{step_name}")


def api_items(path, key, query=None):
    """Read all pages; fail closed on API errors or incomplete results."""
    query = dict(query or {}, per_page=100)
    output = subprocess.run(
        ["gh", "api", "--method", "GET", "--paginate", "--slurp",
         path + "?" + urlencode(query)],
        check=True, capture_output=True, text=True, timeout=90,
    )
    pages = json.loads(output.stdout)
    if not isinstance(pages, list) or not pages:
        raise EvidenceError(f"Missing API response: {key}")
    items = []
    total = None
    seen = set()
    for page in pages:
        if not isinstance(page, dict):
            raise EvidenceError(f"Invalid API page: {key}")
        rows = page.get(key)
        count = page.get("total_count")
        if not isinstance(rows, list) or type(count) is not int or count < 0:
            raise EvidenceError(f"Invalid API response: {key}")
        if total is None:
            total = count
        elif total != count:
            raise EvidenceError(f"Changing API listing: {key}")
        for row in rows:
            if not isinstance(row, dict):
                raise EvidenceError(f"Invalid API item: {key}")
            identifier = row.get("id")
            if type(identifier) is not int or identifier < 1 or identifier in seen:
                raise EvidenceError(f"Invalid or duplicate API item: {key}")
            seen.add(identifier)
            items.append(row)
    if total != len(items):
        raise EvidenceError(f"Incomplete or changing API listing: {key}")
    return items


def main():
    report = {"scope": "automated_ci_evidence_only", "status": "failed", "workflows": {},
              "production_approved": False}
    try:
        sha, repo, ref = (os.environ[k] for k in ("SHA", "REPO", "REF"))
        if ref != "refs/heads/main" or not re.fullmatch(r"[a-f0-9]{40}", sha):
            raise EvidenceError("Release validation requires a full main commit SHA")
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
            raise EvidenceError("Invalid repository")
        report["sha"] = sha
        for workflow, required in REQUIRED.items():
            runs = api_items(f"repos/{repo}/actions/workflows/{workflow}/runs",
                             "workflow_runs", {"head_sha": sha, "branch": "main"})
            run = latest_run(runs, sha)
            run_id, attempt = run["id"], run["run_attempt"]
            if type(run_id) is not int or run_id < 1 or type(attempt) is not int or attempt < 1:
                raise EvidenceError("Invalid run identifier")
            report["workflows"][workflow] = {"run_id": run_id, "attempt": attempt, "status": "failed"}
            jobs = api_items(f"repos/{repo}/actions/runs/{run_id}/attempts/{attempt}/jobs", "jobs")
            verify_jobs(jobs, required)
            report["workflows"][workflow]["status"] = "passed"
            print(f"{workflow}: PASS (run {run_id}, attempt {attempt})")
        report["status"] = "passed"
        print("RELEASE CI EVIDENCE: PASS; separate operational approval still required")
        return 0
    except (EvidenceError, KeyError, TypeError, ValueError, OSError, subprocess.SubprocessError) as exc:
        # Never print the API response, stderr, or credential values.
        message = str(exc) if isinstance(exc, EvidenceError) else type(exc).__name__
        print(f"Release evidence rejected: {message}", file=sys.stderr)
        return 1
    finally:
        with open("release-gate-results.json", "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)
            f.write("\n")


if __name__ == "__main__":
    sys.exit(main())
