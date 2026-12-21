from prometheus_client import Counter, Gauge, Histogram
from core.config import settings
from core.database import engine

# Read process-local pool counters at scrape time without checking out
# a connection, issuing SQL, or exposing database connection details.
DB_POOL_CHECKED_OUT = Gauge(
    "ai_cloud_db_pool_checked_out", "PostgreSQL connections currently checked out"
)
DB_POOL_IDLE = Gauge(
    "ai_cloud_db_pool_idle", "PostgreSQL connections currently idle in the pool"
)
DB_POOL_OVERFLOW = Gauge(
    "ai_cloud_db_pool_overflow", "Current PostgreSQL pool overflow above base capacity"
)
DB_POOL_CAPACITY = Gauge(
    "ai_cloud_db_pool_capacity", "Configured maximum PostgreSQL connections per process"
)
DB_POOL_CHECKED_OUT.set_function(lambda: engine.pool.checkedout())
DB_POOL_IDLE.set_function(lambda: engine.pool.checkedin())
# SQLAlchemy reports negative overflow while the base pool is still filling.
DB_POOL_OVERFLOW.set_function(lambda: max(0, engine.pool.overflow()))
DB_POOL_CAPACITY.set_function(lambda: engine.pool.size() + settings.database_max_overflow)


HTTP_REQUESTS = Counter(
    "ai_cloud_http_requests_total",
    "Total HTTP requests",
    ["method", "route", "status"],
)

HTTP_LATENCY = Histogram(
    "ai_cloud_http_request_duration_seconds",
    "HTTP request duration in seconds",
    ["method", "route"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25,
             0.5, 1, 2.5, 5, 10, 30, 60),
)


def record_request(method, route, status, duration):
    HTTP_REQUESTS.labels(method, route, str(status)).inc()
    HTTP_LATENCY.labels(method, route).observe(duration)

import os
import secrets
from fastapi import APIRouter, Request, Response, HTTPException
from prometheus_client import generate_latest, CONTENT_TYPE_LATEST

router = APIRouter()


@router.get("/metrics", include_in_schema=False)
async def metrics(request: Request):
    token = os.getenv("PROMETHEUS_TOKEN", "")
    supplied = request.headers.get("Authorization", "")

    if not token or not secrets.compare_digest(
        supplied.encode(), f"Bearer {token}".encode()
    ):
        raise HTTPException(status_code=404)

    return Response(
        content=generate_latest(),
        headers={"Content-Type": CONTENT_TYPE_LATEST},
    )
