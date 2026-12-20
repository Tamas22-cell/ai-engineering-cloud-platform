import asyncio
import random
from collections.abc import Awaitable, Callable
from typing import TypeVar

T = TypeVar("T")


async def retry_async(
    operation: Callable[[], Awaitable[T]],
    *,
    retry_on: tuple[type[Exception], ...],
    attempts: int = 3,
    timeout: float = 10.0,
    base_delay: float = 0.5,
    max_delay: float = 5.0,
) -> T:

    if attempts < 1 or timeout <= 0:
        raise ValueError("Invalid retry configuration")

    if base_delay < 0 or max_delay < base_delay:
        raise ValueError("Invalid backoff configuration")

    for attempt in range(attempts):
        try:
            return await asyncio.wait_for(
                operation(),
                timeout=timeout,
            )

        except retry_on:
            if attempt == attempts - 1:
                raise

            delay = min(
                max_delay,
                base_delay * (2 ** attempt),
            )

            await asyncio.sleep(
                random.uniform(0, delay)
            )

    raise RuntimeError("Retry exhausted")
