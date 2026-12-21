"""Real dependency outage drill, restricted to disposable GitHub Actions services.

Never use this script on a workstation or a hosted application database.
No provider calls, user data or public network endpoints.
"""
import asyncio
import json
import os
from pathlib import Path
import re
import subprocess
import time
from uuid import uuid4

EXPECTED_DB = "postgresql+asyncpg://postgres:postgres@localhost:5432/aiplatform"
EXPECTED_REDIS = "redis://localhost:6379/0"


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True, timeout=40).strip()


def require_ci_services():
    if (os.getenv("GITHUB_ACTIONS") != "true"
            or os.getenv("CI_DEPENDENCY_DRILL") != "disposable-services-only"
            or os.getenv("DATABASE_URL") != EXPECTED_DB
            or os.getenv("REDIS_URL") != EXPECTED_REDIS):
        raise RuntimeError("Refusing drill outside disposable CI services")
    if os.getenv("DOCKER_HOST") and not os.environ["DOCKER_HOST"].startswith("unix://"):
        raise RuntimeError("Remote Docker is not allowed")
    endpoint = docker("context", "inspect", docker("context", "show"), "--format", "{{.Endpoints.docker.Host}}")
    if not endpoint.startswith("unix://"):
        raise RuntimeError("Expected local Docker socket")
    services = {}
    for kind, env, image, port in [
        ("postgres", "CI_POSTGRES_ID", "pgvector/pgvector:pg16", "5432/tcp"),
        ("redis", "CI_REDIS_ID", "redis:7-alpine", "6379/tcp"),
    ]:
        cid = os.getenv(env, "")
        if not re.fullmatch(r"[a-f0-9]{64}", cid):
            raise RuntimeError("Missing or invalid CI service ID")
        info = json.loads(docker("inspect", cid))[0]
        bindings = info["NetworkSettings"]["Ports"].get(port) or []
        if (info["Id"] != cid or info["Config"]["Image"] != image
                or not info["State"]["Running"]
                or not any(b["HostPort"] == port.split("/")[0] for b in bindings)):
            raise RuntimeError("Unexpected CI service identity or port")
        services[kind] = cid
    if len(set(services.values())) != 2:
        raise RuntimeError("CI service identities must differ")
    return services


async def run_drill(services):
    from fastapi import FastAPI, Depends
    from httpx import ASGITransport, AsyncClient
    from api import health
    from core.config import settings
    from core.database import engine
    from core.circuit_breaker import CircuitState
    from core.rate_limit import rate_limit
    from core.security import create_refresh_token
    from core.sessions import save_refresh_token, consume_refresh_token
    from core.prometheus_metrics import router as metrics_router
    from prometheus_client.parser import text_string_to_metric_families
    from unittest.mock import patch
    from sqlalchemy import text
    from sqlalchemy.exc import DBAPIError

    if settings.database_url != EXPECTED_DB or settings.redis_url != EXPECTED_REDIS:
        raise RuntimeError("Effective application settings do not match disposable services")
    # Use the actual health router, DB pool, limiter, breaker and session implementation.
    # No application startup, external traces, bootstrap or LLM calls.
    app = FastAPI()
    app.include_router(health.router)
    app.include_router(metrics_router)
    fixture_path = "/ci-rate-limit-" + uuid4().hex

    @app.get(fixture_path, dependencies=[Depends(rate_limit(2, 60))])
    async def limited():
        return {"ok": True}

    pending = set()
    evidence = {"scope": "disposable_ci_services", "checks": {}, "production_verified": False}
    started = time.monotonic()

    async def expect(client, path, status, body=None):
        response = await asyncio.wait_for(client.get(path), timeout=12)
        assert response.status_code == status, (path, response.status_code, status)
        if body is not None:
            assert all(response.json().get(k) == v for k, v in body.items()), path
        return response

    async def recover(client, path, body, timeout=60):
        start = time.monotonic()
        while time.monotonic() - start < timeout:
            response = await asyncio.wait_for(client.get(path), timeout=12)
            if response.status_code == 200 and all(response.json().get(k) == v for k, v in body.items()):
                return round(time.monotonic() - start, 3)
            await asyncio.sleep(1)
        raise AssertionError("Recovery deadline exceeded: " + path)

    async def stop(kind):
        pending.add(kind)
        await asyncio.to_thread(docker, "stop", "-t", "5", services[kind])

    async def start(kind):
        await asyncio.to_thread(docker, "start", services[kind])

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://ci-fixture") as client:
        try:
            await expect(client, "/health/live", 200, {"status": "ok"})
            await expect(client, "/health/ready", 200, {"status": "ready", "database": "connected"})
            await expect(client, "/health/integrations", 200, {"redis": "connected"})
            evidence["checks"]["baseline"] = True

            # Scrape the authenticated endpoint during a real checkout and after
            # check-in. No SQL or extra connection is needed for the scrape.
            async def pool_sample():
                response = await asyncio.wait_for(client.get("/metrics",headers={"Authorization":"Bearer ci-pool-fixture"}),timeout=12)
                assert response.status_code == 200
                return {s.name:s.value for family in text_string_to_metric_families(response.text) for s in family.samples}
            with patch.dict(os.environ, {"PROMETHEUS_TOKEN":"ci-pool-fixture"}):
                await expect(client,"/metrics",404)
                before = await pool_sample()
                assert before["ai_cloud_db_pool_checked_out"] == 0
                assert before["ai_cloud_db_pool_capacity"] == settings.database_pool_size + settings.database_max_overflow
                async with engine.connect() as connection:
                    await connection.execute(text("SELECT 1"))
                    during = await pool_sample()
                    assert during["ai_cloud_db_pool_checked_out"] == 1
                after = await pool_sample()
                assert after["ai_cloud_db_pool_checked_out"] == 0
                assert after["ai_cloud_db_pool_idle"] >= 1
                assert after["ai_cloud_db_pool_overflow"] == 0
                # A genuine cursor error, restricted to the disposable service.
                # Roll back by exiting the connection context, then verify both
                # outcome counts and a successful recovery query.
                async def outcome_counts():
                    response = await asyncio.wait_for(client.get("/metrics",headers={"Authorization":"Bearer ci-pool-fixture"}),timeout=12)
                    assert response.status_code == 200
                    return {s.labels["outcome"]:s.value
                            for family in text_string_to_metric_families(response.text)
                            for s in family.samples
                            if s.name == "ai_cloud_db_query_duration_seconds_count"}
                counts_before = await outcome_counts()
                try:
                    async with engine.connect() as connection:
                        await connection.execute(text("SELECT 1/0"))
                except DBAPIError:
                    pass
                else:
                    raise AssertionError("Expected disposable division-by-zero error")
                async with engine.connect() as connection:
                    assert (await connection.execute(text("SELECT 1"))).scalar_one() == 1
                counts_after = await outcome_counts()
                assert counts_after["error"] == counts_before["error"] + 1
                assert counts_after["success"] == counts_before["success"] + 1
                evidence["checks"]["database_query_outcomes_and_recovery"] = True
            evidence["checks"]["authenticated_pool_metrics_real_checkout"] = True

            await stop("postgres")
            await expect(client, "/health/live", 200, {"status": "ok"})
            await expect(client, "/health/ready", 503, {"status": "not_ready", "database": "disconnected"})
            await expect(client, "/health/integrations", 200, {"redis": "connected"})
            evidence["checks"]["postgres_outage"] = True
            await start("postgres")
            evidence["postgres_recovery_seconds"] = await recover(client, "/health/ready", {"status": "ready", "database": "connected"})
            pending.remove("postgres")
            evidence["checks"]["postgres_recovery"] = True

            # Confirm genuine Redis-backed limiter behavior before interruption.
            await expect(client, fixture_path, 200, {"ok": True})
            await expect(client, fixture_path, 200, {"ok": True})
            limited_response = await expect(client, fixture_path, 429)
            assert int(limited_response.headers["Retry-After"]) > 0
            evidence["checks"]["redis_rate_limit"] = True

            token = create_refresh_token(str(uuid4()))
            await save_refresh_token(token)
            # Atomic GETDEL: exactly one concurrent consumer may succeed.
            assert sorted(await asyncio.gather(consume_refresh_token(token), consume_refresh_token(token))) == [False, True]
            evidence["checks"]["redis_atomic_token_consumption"] = True

            await stop("redis")
            await expect(client, "/health/live", 200, {"status": "ok"})
            await expect(client, "/health/ready", 200, {"status": "ready", "database": "connected"})
            for _ in range(3):
                await expect(client, "/health/integrations", 200, {"redis": "disconnected"})
            assert health.redis_breaker.state == CircuitState.OPEN
            await expect(client, fixture_path, 503, {"detail": "Rate limiting service unavailable"})
            evidence["checks"]["redis_outage_fail_closed"] = True

            await start("redis")
            # Real recovery wait: do not manipulate breaker clocks or replace the provider.
            evidence["redis_recovery_seconds"] = await recover(client, "/health/integrations", {"redis": "connected"})
            assert health.redis_breaker.state == CircuitState.CLOSED
            pending.remove("redis")
            evidence["checks"]["redis_breaker_recovery"] = True
            await expect(client, "/health/live", 200, {"status": "ok"})
            await expect(client, "/health/ready", 200, {"status": "ready", "database": "connected"})

            fresh = create_refresh_token(str(uuid4()))
            await save_refresh_token(fresh)
            assert sorted(await asyncio.gather(consume_refresh_token(fresh), consume_refresh_token(fresh))) == [False, True]
            evidence["checks"]["redis_session_after_recovery"] = True
            # A fresh route key proves new rate-limit requests work after recovery,
            # without assuming the previous rate-limit window survives a restart.
            fresh_path = "/ci-rate-limit-" + uuid4().hex
            app.add_api_route(fresh_path, limited, methods=["GET"], dependencies=[Depends(rate_limit(2, 60))])
            await expect(client, fresh_path, 200)
            await expect(client, fresh_path, 200)
            await expect(client, fresh_path, 429)
            evidence["checks"]["redis_rate_limit_after_recovery"] = True
        finally:
            try:
                errors = []
                for kind in sorted(pending):
                    try:
                        await start(kind)
                    except Exception:
                        errors.append(kind)
                if errors:
                    raise RuntimeError("CI service cleanup failed: " + ", ".join(errors))
            finally:
                await engine.dispose()
    evidence["elapsed_seconds"] = round(time.monotonic() - started, 3)
    evidence["status"] = "passed"
    Path("dependency-recovery-results.json").write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    print(json.dumps(evidence, indent=2))


if __name__ == "__main__":
    asyncio.run(run_drill(require_ci_services()))
