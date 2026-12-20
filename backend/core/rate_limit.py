import hashlib

import redis.asyncio as redis
from fastapi import HTTPException, Request, status

from core.config import settings


def rate_limit(max_requests: int, window_seconds: int = 60):
    if max_requests < 1 or window_seconds < 1:
        raise ValueError("Invalid rate limit configuration")

    async def check_rate_limit(request: Request):
        client_ip = request.client.host if request.client else "unknown"
        ip_hash = hashlib.sha256(client_ip.encode()).hexdigest()

        route = request.scope.get("route")
        route_path = getattr(route, "path", request.url.path)

        key = f"rate_limit:{request.method}:{route_path}:{ip_hash}"

        client = redis.from_url(
            settings.redis_url,
            decode_responses=True,
            socket_connect_timeout=3,
            socket_timeout=3,
        )

        try:
            async with client.pipeline(transaction=True) as pipe:
                pipe.incr(key)
                pipe.expire(key, window_seconds, nx=True)
                pipe.ttl(key)
                results = await pipe.execute()

        except redis.RedisError:
            raise HTTPException(
                status_code=503,
                detail="Rate limiting service unavailable",
            )
        finally:
            await client.aclose()

        if results[0] > max_requests:
            raise HTTPException(
                status_code=429,
                detail="Too many requests",
                headers={
                    "Retry-After": str(max(1, results[2]))
                },
            )

    return check_rate_limit
