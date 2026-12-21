"""Process-local, fail-fast admission limits for HTTP requests."""
from threading import Lock

from starlette.responses import JSONResponse

from core.request_body_limit import is_pdf_upload, request_path

# Do not reserve capacity for expensive integration checks or external probes.
RESERVED_PATHS = frozenset({"/health/live", "/health/ready", "/metrics"})


class RequestAdmissionMiddleware:
    def __init__(self, app, *, max_requests=16, max_uploads=2, max_probes=4):
        if min(max_requests, max_uploads, max_probes) < 1:
            raise ValueError("Admission limits must be positive")
        self.app = app
        self.max_requests = max_requests
        self.max_uploads = min(max_uploads, max_requests)
        self.max_probes = max_probes
        self._active_requests = 0
        self._active_uploads = 0
        self._active_probes = 0
        self._lock = Lock()

    def _try_admit(self, probe, upload):
        # No await or I/O while holding this small lock. Counters are safe
        # even if a test server uses multiple event loops in one process.
        with self._lock:
            if probe:
                if self._active_probes >= self.max_probes:
                    return False
                self._active_probes += 1
            else:
                if self._active_requests >= self.max_requests:
                    return False
                if upload and self._active_uploads >= self.max_uploads:
                    return False
                self._active_requests += 1
                if upload:
                    self._active_uploads += 1
            return True

    def _release(self, probe, upload):
        with self._lock:
            if probe:
                self._active_probes -= 1
            else:
                self._active_requests -= 1
                if upload:
                    self._active_uploads -= 1

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        probe = scope["method"] == "GET" and request_path(scope) in RESERVED_PATHS
        upload = is_pdf_upload(scope)
        if not self._try_admit(probe, upload):
            response = JSONResponse(
                {"detail": "Server temporarily busy"},
                status_code=503,
                headers={"Retry-After": "1"},
            )
            return await response(scope, receive, send)
        try:
            await self.app(scope, receive, send)
        finally:
            # Release on successful responses, errors, disconnects and
            # cancellation. Never release just because response headers start.
            self._release(probe, upload)
