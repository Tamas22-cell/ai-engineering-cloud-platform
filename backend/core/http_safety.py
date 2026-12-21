"""Safe error-response metadata; do not reflect untrusted request values."""
from fastapi.responses import JSONResponse

METHODS = frozenset({"GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD", "TRACE", "CONNECT"})
LOCATIONS = frozenset({"body", "query", "path", "header", "cookie"})


def safe_method(method):
    return method if method in METHODS else "OTHER"


def validation_error_response(exc):
    # Pydantic input, ctx, msg and nested dict keys may contain secrets.
    # Preserve the list-of-errors contract but not arbitrary values or paths.
    details = []
    for error in exc.errors()[:20]:
        loc = error.get("loc") or ()
        source = loc[0] if loc and isinstance(loc[0], str) and loc[0] in LOCATIONS else "request"
        details.append({"loc": [source], "msg": "Invalid request value", "type": "validation_error"})
    return JSONResponse(status_code=422, content={"detail": details}, headers={"Cache-Control": "no-store"})
