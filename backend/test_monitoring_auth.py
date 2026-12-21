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
