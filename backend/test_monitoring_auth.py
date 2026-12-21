"""Monitoring authentication tests with an isolated ASGI client."""
from fastapi.testclient import TestClient
from main import app


def test_monitoring_auth_missing_wrong_and_valid(monkeypatch):
    client = TestClient(app)
    monkeypatch.delenv("MONITORING_API_KEY", raising=False)
    assert client.get("/agent/metrics").status_code == 503
    monkeypatch.setenv("MONITORING_API_KEY", "fixture-monitoring-key")
    assert client.get("/agent/metrics").status_code == 401
    assert client.get("/agent/metrics", headers={"X-Monitoring-Key": "wrong"}).status_code == 401
    response = client.get("/agent/metrics", headers={"X-Monitoring-Key": "fixture-monitoring-key"})
    assert response.status_code == 200
    assert "total_runs" in response.json()


from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from api import unified_agent
from core import rbac
from core.dependencies import get_current_user


def test_browser_metrics_require_authentication_even_with_machine_key(monkeypatch):
    monkeypatch.setenv("MONITORING_API_KEY", "fixture-monitoring-key")
    read = Mock()
    monkeypatch.setattr(unified_agent, "get_metrics", read)
    response = TestClient(app).get("/agent/metrics/admin", headers={"X-Monitoring-Key": "fixture-monitoring-key"})
    assert response.status_code == 401
    read.assert_not_called()


@pytest.mark.parametrize("role,expected", [("viewer",403), ("developer",403), ("admin",200)])
def test_browser_metrics_enforce_admin_role(monkeypatch, role, expected):
    async def current_user():
        return SimpleNamespace(id="fixture-user", role=role, is_active=True)
    monkeypatch.setitem(app.dependency_overrides, get_current_user, current_user)
    monkeypatch.setattr(rbac, "save_audit_event", AsyncMock())
    read = Mock(return_value={"total_runs": 0})
    monkeypatch.setattr(unified_agent, "get_metrics", read)
    response = TestClient(app).get("/agent/metrics/admin")
    assert response.status_code == expected
    assert read.call_count == (1 if role == "admin" else 0)
