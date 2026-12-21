"""Regression tests for HTTP response security headers."""
from fastapi.testclient import TestClient
from main import app


def test_security_headers_on_success_response():
    with TestClient(app) as client:
        response = client.get("/")
    assert response.status_code == 200
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers.get("X-Request-ID")


def test_security_headers_on_unauthenticated_response():
    with TestClient(app) as client:
        response = client.get("/auth/me")
    assert response.status_code == 401
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert response.headers["X-Frame-Options"] == "DENY"


from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
import pytest
import main
from core.dependencies import get_current_user
from core.http_safety import safe_method
from core.rate_limit import rate_limit


def test_no_store_on_auth_failure_and_public_response():
    client = TestClient(app)
    assert client.get("/").headers["cache-control"] == "no-store"
    assert client.get("/auth/me").headers["cache-control"] == "no-store"


def test_unexpected_error_is_generic_and_no_traceback_logged(monkeypatch):
    async def failing_user():
        raise RuntimeError("private-error-fixture")
    log = Mock()
    monkeypatch.setattr(main, "logger", log)
    monkeypatch.setitem(app.dependency_overrides, get_current_user, failing_user)
    response = TestClient(app).get("/auth/me")
    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-request-id"]
    assert log.error.call_args.kwargs["error_type"] == "RuntimeError"
    assert "private-error-fixture" not in repr(log.mock_calls)
    log.exception.assert_not_called()


def test_auth_validation_does_not_reflect_invalid_credentials():
    # Refresh does not require the database for schema validation.
    response = TestClient(app).post("/auth/refresh", json={"refresh_token": {"private-token-fixture":"private-value-fixture"}})
    assert response.status_code == 422
    assert "private-token-fixture" not in response.text
    assert "private-value-fixture" not in response.text
    assert response.json()["detail"][0]["msg"] == "Invalid request value"
    assert response.headers["cache-control"] == "no-store"


def test_unrecognized_http_methods_do_not_create_unique_metric_labels():
    assert safe_method("GET") == "GET"
    assert safe_method("FIXTURE-UNRECOGNIZED") == "OTHER"
