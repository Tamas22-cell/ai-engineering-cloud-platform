from fastapi import FastAPI
from fastapi.testclient import TestClient
from core.prometheus_metrics import router

app = FastAPI()
app.include_router(router)
client = TestClient(app)


def test_missing_token_config(monkeypatch):
    monkeypatch.delenv("PROMETHEUS_TOKEN", raising=False)
    assert client.get("/metrics").status_code == 404


def test_missing_authorization(monkeypatch):
    monkeypatch.setenv("PROMETHEUS_TOKEN", "test-token")
    assert client.get("/metrics").status_code == 404


def test_wrong_token(monkeypatch):
    monkeypatch.setenv("PROMETHEUS_TOKEN", "test-token")
    response = client.get(
        "/metrics",
        headers={"Authorization": "Bearer wrong-token"},
    )
    assert response.status_code == 404


def test_valid_token(monkeypatch):
    monkeypatch.setenv("PROMETHEUS_TOKEN", "test-token")
    response = client.get(
        "/metrics",
        headers={"Authorization": "Bearer test-token"},
    )
    assert response.status_code == 200
    assert "text/plain" in response.headers["content-type"]
    assert "ai_cloud_http_requests_total" in response.text
    assert "ai_cloud_http_request_duration_seconds" in response.text


def test_request_counter():
    from core.prometheus_metrics import HTTP_REQUESTS, record_request

    metric = HTTP_REQUESTS.labels("GET", "/unit-test", "200")
    before = metric._value.get()
    record_request("GET", "/unit-test", 200, 0.125)
    assert metric._value.get() == before + 1


def test_latency_histogram():
    from core.prometheus_metrics import HTTP_LATENCY, record_request

    metric = HTTP_LATENCY.labels("GET", "/latency-test")
    before = metric._sum.get()
    record_request("GET", "/latency-test", 200, 0.125)
    assert abs(metric._sum.get() - before - 0.125) < 1e-9
