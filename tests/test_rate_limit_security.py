"""Additional rate-limit security regression tests."""
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from core.rate_limit import rate_limit


def request(path, ip):
    return Request({
        "type": "http", "method": "POST", "path": path,
        "headers": [], "client": (ip, 1234), "scheme": "http",
        "server": ("testserver", 80), "query_string": b"",
    })


def mock_redis(count):
    pipe = MagicMock()
    pipe.execute = AsyncMock(return_value=[count, True, 45])
    client = MagicMock()
    client.aclose = AsyncMock()
    client.pipeline.return_value.__aenter__.return_value = pipe
    return client, pipe


@pytest.mark.asyncio
async def test_rate_limit_returns_retry_after():
    client, _ = mock_redis(6)
    with patch("core.rate_limit.redis.from_url", return_value=client):
        with pytest.raises(HTTPException) as exc:
            await rate_limit(5, window_seconds=45)(request("/auth/login", "127.0.0.1"))
    assert exc.value.status_code == 429
    assert exc.value.headers["Retry-After"] == "45"
    client.aclose.assert_awaited_once()


@pytest.mark.asyncio
async def test_rate_limit_key_separates_paths_and_ips():
    client, pipe = mock_redis(1)
    with patch("core.rate_limit.redis.from_url", return_value=client):
        await rate_limit(5)(request("/auth/login", "127.0.0.1"))
        await rate_limit(5)(request("/auth/register", "127.0.0.1"))
        await rate_limit(5)(request("/auth/login", "127.0.0.2"))
    keys = [call.args[0] for call in pipe.incr.call_args_list]
    assert len(set(keys)) == 3
    assert all(key.startswith("rate_limit:") for key in keys)
    assert all("127.0.0." not in key for key in keys)


@pytest.mark.asyncio
async def test_rate_limit_transaction_and_normalized_route_key():
    from types import SimpleNamespace
    client, pipe = mock_redis(1)
    first = request("/items/1", "127.0.0.1")
    second = request("/items/2", "127.0.0.1")
    first.scope["route"] = second.scope["route"] = SimpleNamespace(path="/items/{id}")
    with patch("core.rate_limit.redis.from_url", return_value=client):
        await rate_limit(5, 45)(first)
        await rate_limit(5, 45)(second)
    keys = [call.args[0] for call in pipe.incr.call_args_list]
    assert keys[0] == keys[1]
    assert "/items/{id}" in keys[0]
    client.pipeline.assert_called_with(transaction=True)
    pipe.expire.assert_called_with(keys[0], 45, nx=True)
    pipe.ttl.assert_called_with(keys[0])


@pytest.mark.asyncio
async def test_redis_failure_closes_client_and_redacts_error():
    import redis.asyncio as redis
    client, pipe = mock_redis(1)
    pipe.execute.side_effect = redis.RedisError("private synthetic redis detail")
    with patch("core.rate_limit.redis.from_url", return_value=client):
        with pytest.raises(HTTPException) as exc:
            await rate_limit(5)(request("/auth/login", "127.0.0.1"))
    assert exc.value.status_code == 503
    assert exc.value.detail == "Rate limiting service unavailable"
    client.aclose.assert_awaited_once()
