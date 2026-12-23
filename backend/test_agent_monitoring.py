"""Offline agent monitoring tests; no provider or blockchain requests."""
from collections import deque
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from agents import monitoring
from api import unified_agent


@pytest.fixture
def isolated_runs(monkeypatch):
    monkeypatch.setattr(monitoring, "_runs", deque(maxlen=1000))


def test_empty_monitoring_metrics(isolated_runs):
    metrics = monitoring.get_metrics()
    assert metrics["total_runs"] == 0
    assert metrics["recent_runs"] == []


def test_monitoring_aggregates_and_bounded_history(isolated_runs):
    for i in range(1005):
        monitoring.record_run(10, ["fixture"], i % 2 == 0)
    metrics = monitoring.get_metrics()
    assert metrics["total_runs"] == 1000
    assert metrics["successful_runs"] == 500
    assert metrics["failed_runs"] == 500
    assert metrics["success_rate"] == 50
    assert metrics["average_duration_ms"] == 10
    assert len(metrics["recent_runs"]) == 20


@pytest.mark.asyncio
async def test_agent_success_records_tools_without_external_calls(monkeypatch, isolated_runs):
    messages = [SimpleNamespace(type="tool", name="fixture_tool"),
                SimpleNamespace(type="ai", content="fixture response")]
    agent = SimpleNamespace(ainvoke=AsyncMock(return_value={"messages": messages}))
    monkeypatch.setattr(unified_agent, "create_unified_agent", AsyncMock(return_value=agent))
    result = await unified_agent.invoke_agent(unified_agent.AgentRequest(message="fixture prompt"))
    assert result == {"response": "fixture response", "tools_used": ["fixture_tool"]}
    metrics = monitoring.get_metrics()
    assert metrics["successful_runs"] == 1
    assert metrics["recent_runs"][0]["tools_used"] == ["fixture_tool"]
    agent.ainvoke.assert_awaited_once()


@pytest.mark.parametrize("duration,tools,success", [
    (-1, [], True), (float("nan"), [], True), (float("inf"), [], True),
    (True, [], True), ("12", [], True), (10**400, [], True),
    (10, "tool", True), (10, [None], True), (10, [" "], True),
    (10, [], "false"), (10, [], 1),
])
def test_invalid_telemetry_not_recorded(isolated_runs, duration, tools, success):
    with pytest.raises(ValueError):
        monitoring.record_run(duration, tools, success)
    assert monitoring.get_metrics()["total_runs"] == 0


def test_monitoring_snapshot_cannot_mutate_history(isolated_runs):
    tools = ["fixture"]
    monitoring.record_run(10, tools, True)
    tools.append("outside")
    snapshot = monitoring.get_metrics()
    snapshot["recent_runs"][0]["success"] = False
    snapshot["recent_runs"][0]["tools_used"].append("outside")
    current = monitoring.get_metrics()
    assert current["successful_runs"] == 1
    assert current["recent_runs"][0]["tools_used"] == ["fixture"]


def test_large_finite_duration_aggregate(isolated_runs):
    import json
    monitoring.record_run(1e308, [], True)
    monitoring.record_run(1e308, [], False)
    result = monitoring.get_metrics()
    assert result["average_duration_ms"] == 1e308
    json.dumps(result, allow_nan=False)
