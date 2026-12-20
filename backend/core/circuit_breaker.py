import asyncio
import time
from enum import Enum


class CircuitState(str, Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class CircuitOpenError(RuntimeError):
    pass


class CircuitBreaker:

    def __init__(
        self,
        failure_threshold=5,
        recovery_timeout=30.0,
        timeout=10.0,
    ):
        if min(failure_threshold, recovery_timeout, timeout) <= 0:
            raise ValueError("Invalid circuit configuration")

        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.timeout = timeout
        self.failures = 0
        self.opened_at = 0.0
        self.state = CircuitState.CLOSED
        self.lock = asyncio.Lock()
        self.generation = 0

    async def call(self, operation):

        async with self.lock:
            if self.state == CircuitState.OPEN:
                elapsed = time.monotonic() - self.opened_at

                if elapsed < self.recovery_timeout:
                    raise CircuitOpenError("Circuit is open")

                self.state = CircuitState.HALF_OPEN

            elif self.state == CircuitState.HALF_OPEN:
                raise CircuitOpenError("Recovery probe running")

            generation = self.generation
            probe = self.state == CircuitState.HALF_OPEN

        try:
            result = await asyncio.wait_for(
                operation(),
                timeout=self.timeout,
            )

        except (Exception, asyncio.CancelledError):
            async with self.lock:
                if generation == self.generation:
                    self.failures += 1

                    if probe or self.failures >= self.failure_threshold:
                        self.state = CircuitState.OPEN
                        self.opened_at = time.monotonic()
                        self.generation += 1
            raise

        async with self.lock:
            if generation == self.generation:
                self.failures = 0
                self.state = CircuitState.CLOSED

        return result

    def status(self):
        return {
            "state": self.state.value,
            "failures": self.failures,
            "failure_threshold": self.failure_threshold,
            "recovery_timeout": self.recovery_timeout,
        }
