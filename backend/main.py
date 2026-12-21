from api.unified_agent import router as unified_agent_router
from api.rag import router as rag_router
from api.agents import router as agents_router
from api.finops import router as finops_router
from contextlib import asynccontextmanager
import os

import structlog
from time import perf_counter
from uuid import uuid4

from fastapi import Request
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from core.http_safety import validation_error_response, safe_method
from fastapi.middleware.cors import CORSMiddleware

from api.health import router as health_router
from core.config import settings
from core.langfuse_tracing import configure_langfuse
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

logger = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Privileged, opt-in, one-account bootstrap for free-tier deployments without Shell.
    # No HTTP endpoint; disabled unless BOTH environment variables are configured.
    bootstrap_email = os.getenv("ONE_TIME_DEVELOPER_EMAIL", "").strip().lower()
    bootstrap_enabled = os.getenv("ONE_TIME_DEVELOPER_CONFIRM", "") == "YES"
    if bootstrap_email and bootstrap_enabled:
        from scripts.grant_developer import grant_developer
        try:
            await grant_developer(bootstrap_email, confirm=True)
            logger.info("developer_bootstrap_completed")
        except Exception as exc:
            # A missing or mismatched account must never take the API offline.
            logger.error("developer_bootstrap_failed_no_role_change", error_type=type(exc).__name__)

    # Separate, explicit, single-account admin bootstrap. This is deliberately
    # not exposed as an HTTP endpoint. Remove both Render variables immediately
    # after the successful deployment/startup that grants the role.
    admin_email = os.getenv("ONE_TIME_ADMIN_EMAIL", "").strip().lower()
    admin_enabled = os.getenv("ONE_TIME_ADMIN_CONFIRM", "") == "YES"
    if admin_email and admin_enabled:
        from scripts.grant_admin import grant_admin
        try:
            await grant_admin(admin_email, confirm=True)
            logger.info("admin_bootstrap_completed")
        except Exception as exc:
            # A missing/mismatched account must never take the API offline.
            logger.error("admin_bootstrap_failed_no_role_change", error_type=type(exc).__name__)

    tracer_provider = configure_langfuse()
    logger.info(
        "application_startup",
        environment=settings.environment,
    )
    yield
    if tracer_provider is not None:
        tracer_provider.shutdown()
    logger.info("application_shutdown")


app = FastAPI(
    title="AI Engineering Cloud Platform",
    version="0.1.0",
    description="Phase 1: Auth, Database, Health, Dashboard Backend",
    lifespan=lifespan,
)

FastAPIInstrumentor.instrument_app(app, excluded_urls="health/(live|ready|integrations(/langfuse-probe)?)")


@app.exception_handler(RequestValidationError)
async def safe_validation_error(request: Request, exc: RequestValidationError):
    return validation_error_response(exc)


# Inside observability and CORS so rejected requests retain response headers
# and are recorded by the existing monitoring middleware.
from core.request_body_limit import BodyLimitMiddleware
app.add_middleware(BodyLimitMiddleware)

# Admission precedes body buffering and is held until the ASGI request ends.
from core.request_admission import RequestAdmissionMiddleware
app.add_middleware(
    RequestAdmissionMiddleware,
    max_requests=settings.max_concurrent_requests,
    max_uploads=settings.max_concurrent_uploads,
    max_probes=settings.max_concurrent_probes,
)


@app.middleware("http")
async def request_observability(request: Request, call_next):
    """Log request metadata only; never log tokens, prompts or document contents."""
    request_id = str(uuid4())
    start = perf_counter()
    try:
        response = await call_next(request)
    except Exception as exc:
        # Exception messages, repr and traceback may contain prompts, tokens,
        # provider URLs or database parameters. Log only the exception class.
        logger.error(
            "http_request_failed",
            request_id=request_id,
            method=safe_method(request.method),
            route=getattr(request.scope.get("route"), "path", "unmatched"),
            error_type=type(exc).__name__,
            duration_ms=round((perf_counter() - start) * 1000, 2),
        )
        response = JSONResponse(status_code=500, content={"detail": "Internal server error"})
    logger.info(
        "http_request_completed",
        request_id=request_id,
        method=safe_method(request.method),
        route=getattr(request.scope.get("route"), "path", "unmatched"),
        status_code=response.status_code,
        duration_ms=round((perf_counter() - start) * 1000, 2),
    )
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Cache-Control"] = "no-store"
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=[
        "Authorization",
        "Content-Type",
        "Accept",
        "X-Request-ID",
        "X-Monitoring-Key",
    ],
    expose_headers=["X-Request-ID", "Retry-After"],
    max_age=600,
)

app.include_router(health_router)


@app.get("/")
async def root() -> dict[str, str]:
    return {
        "message": "AI Engineering Cloud Platform API",
        "status": "Phase 1",
    }
from api.auth import router as auth_router
app.include_router(auth_router)

from api.admin import router as admin_router
app.include_router(admin_router)

app.include_router(agents_router)

app.include_router(rag_router)
app.include_router(finops_router)

from api.rag_upload import router as rag_upload_router
app.include_router(rag_upload_router)

from api.rag_documents import router as rag_documents_router
app.include_router(rag_documents_router)

from api.rag_index import router as rag_index_router
app.include_router(rag_index_router)

from api.model_registry import router as model_registry_router
app.include_router(model_registry_router)

from api.experiments import router as experiments_router
app.include_router(experiments_router)

from api.training import router as training_router
app.include_router(training_router)

from api.quantum import router as quantum_router
app.include_router(quantum_router)
app.include_router(unified_agent_router)


from api.privacy import router as privacy_router
app.include_router(privacy_router)

from api.multi_agent import router as multi_agent_router
app.include_router(multi_agent_router)

from api.human_in_the_loop import router as approval_router
app.include_router(approval_router)

from api.model_drift import router as model_drift_router
app.include_router(model_drift_router)

from api.prompt_management import router as prompt_management_router
app.include_router(prompt_management_router)

from core.prometheus_metrics import router as prometheus_router
app.include_router(prometheus_router)

from core.prometheus_metrics import record_request


@app.middleware("http")
async def prometheus_monitoring(request: Request, call_next):
    start = perf_counter()
    status = 500

    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        if request.url.path != "/metrics":
            route = getattr(
                request.scope.get("route"),
                "path",
                "unmatched",
            )
            record_request(
                safe_method(request.method),
                route,
                status,
                perf_counter() - start,
            )
