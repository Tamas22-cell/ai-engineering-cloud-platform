import pytest

from core.resilience import retry_async
from core.circuit_breaker import (
    CircuitBreaker,
    CircuitOpenError,
    CircuitState,
)


@pytest.mark.asyncio
async def test_retry_recovery():
    calls = 0

    async def operation():
        nonlocal calls
        calls += 1
        if calls < 3:
            raise ConnectionError("Temporary failure")
        return "ok"

    result = await retry_async(
        operation,
        retry_on=(ConnectionError,),
        attempts=3,
        base_delay=0,
    )

    assert result == "ok"
    assert calls == 3


@pytest.mark.asyncio
async def test_retry_exhausted():
    async def operation():
        raise ConnectionError("Unavailable")

    with pytest.raises(ConnectionError):
        await retry_async(
            operation,
            retry_on=(ConnectionError,),
            attempts=2,
            base_delay=0,
        )


@pytest.mark.asyncio
async def test_circuit_opens():
    breaker = CircuitBreaker(failure_threshold=2)

    async def operation():
        raise ConnectionError("Unavailable")

    for _ in range(2):
        with pytest.raises(ConnectionError):
            await breaker.call(operation)

    assert breaker.state == CircuitState.OPEN

    with pytest.raises(CircuitOpenError):
        await breaker.call(operation)


@pytest.mark.asyncio
async def test_circuit_recovery():
    breaker = CircuitBreaker(failure_threshold=1)

    async def failure():
        raise ConnectionError("Unavailable")

    async def success():
        return "recovered"

    with pytest.raises(ConnectionError):
        await breaker.call(failure)

    breaker.opened_at -= breaker.recovery_timeout

    assert await breaker.call(success) == "recovered"
    assert breaker.state == CircuitState.CLOSED
    assert breaker.failures == 0


@pytest.mark.asyncio
async def test_operation_timeout():
    import asyncio

    breaker = CircuitBreaker(
        failure_threshold=1,
        timeout=0.01,
    )

    async def slow_operation():
        await asyncio.sleep(1)

    with pytest.raises(TimeoutError):
        await breaker.call(slow_operation)

    assert breaker.state == CircuitState.OPEN
