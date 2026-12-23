#!/usr/bin/env python3
"""Exercise the actual production Compose data services on disposable CI infrastructure."""
import json
import os
from pathlib import Path
import secrets
import subprocess
from urllib.parse import quote

def require(condition, message):
    if not condition:
        raise RuntimeError(message)

require(os.environ.get("GITHUB_ACTIONS") == "true"
        and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
        and os.environ.get("CI_DATABASE_AUTH_DRILL") == "disposable-containers-only",
        "Refusing execution outside opted-in GitHub-hosted CI")
require(not os.environ.get("DOCKER_HOST") and not os.environ.get("DOCKER_CONTEXT"),
        "Refusing non-default Docker endpoint")
endpoint = subprocess.check_output(
    ["docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"],
    text=True).strip()
require(endpoint == "unix:///var/run/docker.sock", "Refusing non-local Docker endpoint")

project = "ci-auth-" + secrets.token_hex(8)
# Never inherit deployment credentials; all passwords are ephemeral.
pg = secrets.token_hex(24)
cache = secrets.token_hex(24)
env = dict(os.environ)
env.update(SECRET_KEY=secrets.token_hex(32), PROD_POSTGRES_PASSWORD=pg,
           PROD_REDIS_PASSWORD=cache,
           PROD_DATABASE_URL="postgresql+asyncpg://postgres:" + quote(pg) + "@postgres:5432/aiplatform",
           PROD_REDIS_URL="redis://:" + quote(cache) + "@redis:6379/0")
base = ["docker", "compose", "-p", project, "-f", "docker-compose.yml",
        "-f", "docker-compose.prod.yml"]
report = {"scope": "disposable_ci_compose_data_services", "production_verified": False,
          "status": "FAILED", "checks": {}}
out = Path("database-auth-runtime-results.json")

def run(args, timeout=30):
    return subprocess.run(base + args, env=env, text=True, capture_output=True, timeout=timeout)

def check(name, passed):
    require(passed, name + " failed")
    report["checks"][name] = True
    print(name + ": PASS", flush=True)

def exec_service(service, command):
    return run(["exec", "-T", service, "sh", "-ec", command])

started = False
try:
    # Validate that the selected model has no pre-existing/external volumes.
    model = run(["config", "--format", "json"])
    require(model.returncode == 0, "Compose configuration invalid")
    config = json.loads(model.stdout)
    require(config.get("name") == project, "Unexpected Compose project")
    require(all(not v.get("external") and v.get("name", "").startswith(project + "_")
                for v in config.get("volumes", {}).values()), "Non-disposable volume refused")
    require(all(not n.get("external") and n.get("name", "").startswith(project + "_")
                for n in config.get("networks", {}).values()), "Non-disposable network refused")
    for service in ("postgres", "redis"):
        require(not config["services"][service].get("ports"), "Published data port refused")
        require(not config["services"][service].get("container_name"), "Fixed container name refused")
        require(all(v.get("type") == "volume" for v in config["services"][service].get("volumes", [])),
                "Host mount refused")
    # Refuse even a randomly named project if it already exists.
    existing = run(["ps", "-aq"])
    require(existing.returncode == 0 and not existing.stdout.strip(), "Existing Compose project refused")
    for kind in ("volume", "network"):
        listed = subprocess.run(["docker", kind, "ls", "-q", "--filter",
                                 "label=com.docker.compose.project=" + project],
                                capture_output=True, text=True, timeout=30)
        require(listed.returncode == 0 and not listed.stdout.strip(), "Existing project resource refused")
    started = True
    require(run(["up", "-d", "--wait", "--wait-timeout", "120", "postgres", "redis"], timeout=240).returncode == 0,
            "Data services failed to become healthy")
    # Connect from a separate container on the disposable project network.
    # PostgreSQL images can trust localhost even over TCP; test remote host
    # authentication, which is the path used by the application.
    network = config["networks"]["default"]["name"]
    image = config["services"]["postgres"]["image"]

    def postgres_client(password):
        client_env = dict(env)
        client_env["PGPASSWORD"] = password
        return subprocess.run(
            ["docker", "run", "--rm", "--network", network,
             "--label", "com.docker.compose.project=" + project,
             "-e", "PGPASSWORD", "-e", "PGPASSFILE=/dev/null",
             "-e", "PGCONNECT_TIMEOUT=5", "--entrypoint", "psql", image,
             "-X", "-w", "-h", "postgres", "-U", "postgres", "-d", "aiplatform",
             "-Atc", "SELECT 1"],
            env=client_env, text=True, capture_output=True, timeout=30)

    good = postgres_client(pg)
    check("postgres_correct_password", good.returncode == 0 and good.stdout.strip() == "1")
    bad = postgres_client("invalid-ci-password")
    check("postgres_wrong_password_rejected", bad.returncode != 0 and
          "password authentication failed" in bad.stderr.lower())
    missing = postgres_client("")
    check("postgres_missing_password_rejected", missing.returncode != 0 and
          "no password supplied" in missing.stderr.lower())

    good = exec_service("redis", 'REDISCLI_AUTH="$REDIS_PASSWORD" redis-cli --raw ping')
    check("redis_correct_password", good.returncode == 0 and good.stdout.strip() == "PONG")
    bad = exec_service("redis", "REDISCLI_AUTH=invalid-ci-password redis-cli --raw ping")
    check("redis_wrong_password_rejected", "WRONGPASS" in bad.stderr + bad.stdout
          and "PONG" not in bad.stdout)
    missing = exec_service("redis", "unset REDISCLI_AUTH; redis-cli --raw ping")
    check("redis_missing_password_rejected", "NOAUTH" in missing.stderr + missing.stdout
          and "PONG" not in missing.stdout)
    check("redis_authenticated_write_read",
          exec_service("redis", 'REDISCLI_AUTH="$REDIS_PASSWORD" redis-cli --raw SET ci-auth-check ok').stdout.strip() == "OK"
          and exec_service("redis", 'REDISCLI_AUTH="$REDIS_PASSWORD" redis-cli --raw GET ci-auth-check').stdout.strip() == "ok")
    report["status"] = "PASSED"
finally:
    cleanup_ok = False
    try:
        if started:
            cleanup = run(["down", "--volumes", "--remove-orphans"], timeout=120)
            cleanup_ok = cleanup.returncode == 0
            for kind in ("container", "volume", "network"):
                command = ["docker", kind, "ls", "-q"]
                if kind == "container":
                    command.append("-a")
                command += ["--filter", "label=com.docker.compose.project=" + project]
                remaining = subprocess.run(command, capture_output=True, text=True, timeout=30)
                cleanup_ok = cleanup_ok and remaining.returncode == 0 and not remaining.stdout.strip()
    finally:
        report["cleanup_verified"] = cleanup_ok
        if not cleanup_ok:
            report["status"] = "FAILED"
        out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    require(cleanup_ok, "Disposable Compose cleanup not verified")
print("DATABASE AUTH RUNTIME: PASS (disposable CI only)")
