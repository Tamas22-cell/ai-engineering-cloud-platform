from unittest.mock import AsyncMock, Mock

import pytest
from httpx import ASGITransport, AsyncClient

from main import app
from core.database import get_db
from core.circuit_breaker import CircuitBreaker, CircuitState
from api import health


@pytest.mark.asyncio
async def test_liveness():
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.get("/health/live")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_readiness_database_connected():
    mock_db = AsyncMock()

    async def override_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_db

    try:
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            response = await client.get("/health/ready")

        assert response.status_code == 200
        assert response.json() == {
            "status": "ready",
            "database": "connected",
        }
        mock_db.execute.assert_awaited_once()

    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_readiness_database_disconnected():
    mock_db = AsyncMock()
    mock_db.execute.side_effect = ConnectionError(
        "Database unavailable"
    )

    async def override_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_db

    try:
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            response = await client.get("/health/ready")

        assert response.status_code == 503
        assert response.json() == {
            "status": "not_ready",
            "database": "disconnected",
        }

    finally:
        app.dependency_overrides.clear()

@pytest.mark.asyncio
async def test_integrations_reports_redis_failure_and_recovery(monkeypatch):
    # The HTTP contract intentionally remains 200 for integration detail.
    # Consumers must check the Redis value, not just the HTTP status.
    redis_client = AsyncMock()
    redis_client.ping.side_effect = ConnectionError("fixture disconnected")
    breaker = CircuitBreaker(failure_threshold=1, recovery_timeout=20, timeout=1)
    monkeypatch.setattr(health, "redis_breaker", breaker)
    monkeypatch.setattr(health.redis, "from_url", Mock(return_value=redis_client))
    monkeypatch.delenv("LANGFUSE_PUBLIC_KEY", raising=False)
    monkeypatch.delenv("LANGFUSE_SECRET_KEY", raising=False)

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test",
    ) as client:
        failed = await client.get("/health/integrations")
        assert failed.status_code == 200
        assert failed.json() == {"redis": "disconnected", "langfuse": "not_configured"}
        assert breaker.state == CircuitState.OPEN
        redis_client.aclose.assert_awaited_once()

        # Simulate the recovery window elapsing without sleeping.
        breaker.opened_at -= breaker.recovery_timeout
        redis_client.ping.side_effect = None
        redis_client.ping.return_value = True
        recovered = await client.get("/health/integrations")
        assert recovered.status_code == 200
        assert recovered.json()["redis"] == "connected"
        assert breaker.state == CircuitState.CLOSED
        assert redis_client.aclose.await_count == 2


@pytest.mark.asyncio
@pytest.mark.parametrize("reply", [False, None, "PONG", 1])
async def test_unconfirmed_redis_ping_is_not_connected(monkeypatch, reply):
    client = AsyncMock()
    client.ping.return_value = reply
    breaker = CircuitBreaker(failure_threshold=1, recovery_timeout=20, timeout=1)
    monkeypatch.setattr(health, "redis_breaker", breaker)
    monkeypatch.setattr(health.redis, "from_url", Mock(return_value=client))
    response = await health.integration_health()
    assert response["redis"] == "disconnected"
    assert breaker.state == CircuitState.OPEN
    client.aclose.assert_awaited_once()


@pytest.mark.asyncio
async def test_blank_langfuse_keys_not_configured(monkeypatch):
    client = AsyncMock()
    client.ping.return_value = True
    monkeypatch.setattr(health, "redis_breaker", CircuitBreaker(timeout=1))
    monkeypatch.setattr(health.redis, "from_url", Mock(return_value=client))
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "  ")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "fixture")
    response = await health.integration_health()
    assert response == {"redis": "connected", "langfuse": "not_configured"}
