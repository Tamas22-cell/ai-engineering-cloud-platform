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


def test_pool_metrics_read_current_counters_without_connection(monkeypatch):
    from types import SimpleNamespace
    from unittest.mock import Mock
    from prometheus_client.parser import text_string_to_metric_families
    from core import prometheus_metrics as metrics
    pool = SimpleNamespace(checkedout=lambda:2,checkedin=lambda:1,overflow=lambda:-2,size=lambda:5)
    fake = SimpleNamespace(pool=pool,connect=Mock(side_effect=AssertionError("Scrape must not connect")))
    monkeypatch.setattr(metrics,"engine",fake)
    monkeypatch.setattr(metrics.settings,"database_max_overflow",10)
    monkeypatch.setenv("PROMETHEUS_TOKEN","fixture-token")
    response=client.get("/metrics",headers={"Authorization":"Bearer fixture-token"})
    assert response.status_code==200
    samples={sample.name:sample.value for family in text_string_to_metric_families(response.text) for sample in family.samples}
    assert samples["ai_cloud_db_pool_checked_out"]==2
    assert samples["ai_cloud_db_pool_idle"]==1
    assert samples["ai_cloud_db_pool_overflow"]==0
    assert samples["ai_cloud_db_pool_capacity"]==15
    pool.overflow=lambda:3
    pool.checkedout=lambda:8
    response=client.get("/metrics",headers={"Authorization":"Bearer fixture-token"})
    samples={sample.name:sample.value for family in text_string_to_metric_families(response.text) for sample in family.samples}
    assert samples["ai_cloud_db_pool_overflow"]==3
    assert samples["ai_cloud_db_pool_checked_out"]==8
    fake.connect.assert_not_called()


def test_query_timing_records_one_outcome_per_execution_context():
    from types import SimpleNamespace
    from core import prometheus_metrics as metrics
    success = metrics.DB_QUERY_DURATION.labels("success")
    error = metrics.DB_QUERY_DURATION.labels("error")
    sb, eb = success._sum.get(), error._sum.get()
    context = SimpleNamespace()
    metrics._start_query(None,None,"private SQL",{"private":"value"},context,False)
    metrics._successful_query(None,None,None,None,context,False)
    metrics._failed_query(SimpleNamespace(execution_context=context))
    assert success._sum.get() >= sb
    assert error._sum.get() == eb
    metrics._start_query(None,None,None,None,context,False)
    metrics._failed_query(SimpleNamespace(execution_context=context))
    assert error._sum.get() >= eb
    assert context._ai_cloud_query_started is None
    metrics._failed_query(SimpleNamespace(execution_context=None))


def test_query_timing_does_not_expose_sql_or_parameters(monkeypatch):
    from core import prometheus_metrics as metrics
    from types import SimpleNamespace
    context = SimpleNamespace()
    metrics._start_query(None,None,"private-query-marker",{"password":"private-param-marker"},context,False)
    metrics._successful_query(None,None,None,None,context,False)
    monkeypatch.setenv("PROMETHEUS_TOKEN","fixture-token")
    result = client.get("/metrics",headers={"Authorization":"Bearer fixture-token"})
    assert result.status_code==200
    assert "ai_cloud_db_query_duration_seconds_count" in result.text
    assert "private-query-marker" not in result.text
    assert "private-param-marker" not in result.text


def test_duplicate_scrape_credentials_rejected_before_collection(monkeypatch):
    from unittest.mock import Mock
    from core import prometheus_metrics as metrics
    monkeypatch.setenv("PROMETHEUS_TOKEN", "fixture-token")
    collect = Mock(side_effect=AssertionError("Unauthorized scrape must not collect metrics"))
    monkeypatch.setattr(metrics, "generate_latest", collect)
    for second in ("Bearer fixture-token", "Bearer other-token"):
        response = client.get("/metrics", headers=[("Authorization", "Bearer fixture-token"), ("Authorization", second)])
        assert response.status_code == 404
        assert response.headers["cache-control"] == "no-store"
    collect.assert_not_called()


def test_scrape_responses_are_not_cacheable(monkeypatch):
    monkeypatch.setenv("PROMETHEUS_TOKEN", "fixture-token")
    for token, status in (("fixture-token", 200), ("incorrect", 404)):
        response = client.get("/metrics", headers={"Authorization": "Bearer " + token})
        assert response.status_code == status
        assert response.headers["cache-control"] == "no-store"
