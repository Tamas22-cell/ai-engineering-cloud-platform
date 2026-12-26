from prometheus_client import Counter, Gauge, Histogram
from core.config import settings
from core.database import engine
from sqlalchemy import event
from time import perf_counter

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


# Cursor execution timing only; excludes pool acquisition and ORM processing.
# Fixed outcome labels, never SQL statements, parameters, user IDs or DSNs.
DB_QUERY_DURATION = Histogram(
    "ai_cloud_db_query_duration_seconds",
    "Database cursor execution duration in seconds",
    ["outcome"],
    buckets=(0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 30, 60),
)
DB_QUERY_DURATION.labels("success")
DB_QUERY_DURATION.labels("error")


def _finish_query(context, outcome):
    if context is None:
        return
    started = getattr(context, "_ai_cloud_query_started", None)
    if started is not None:
        context._ai_cloud_query_started = None
        DB_QUERY_DURATION.labels(outcome).observe(max(0, perf_counter() - started))


@event.listens_for(engine.sync_engine, "before_cursor_execute")
def _start_query(conn, cursor, statement, parameters, context, executemany):
    context._ai_cloud_query_started = perf_counter()


@event.listens_for(engine.sync_engine, "after_cursor_execute")
def _successful_query(conn, cursor, statement, parameters, context, executemany):
    _finish_query(context, "success")


@event.listens_for(engine.sync_engine, "handle_error")
def _failed_query(exception_context):
    _finish_query(exception_context.execution_context, "error")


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
    supplied = request.headers.getlist("Authorization")

    if not token or len(supplied) != 1 or not secrets.compare_digest(
        supplied[0].encode(), f"Bearer {token}".encode()
    ):
        raise HTTPException(status_code=404, headers={"Cache-Control": "no-store"})

    return Response(
        content=generate_latest(),
        headers={"Content-Type": CONTENT_TYPE_LATEST, "Cache-Control": "no-store"},
    )
