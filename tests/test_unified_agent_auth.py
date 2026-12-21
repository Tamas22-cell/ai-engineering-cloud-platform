import logging
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import HTTPException

from fastapi.testclient import TestClient

from api import unified_agent as unified_agent_api
from main import app


def test_unified_agent_invoke_requires_authentication(monkeypatch):
    create_agent = AsyncMock()
    monkeypatch.setattr(unified_agent_api, "create_unified_agent", create_agent)

    with TestClient(app) as client:
        response = client.post("/agent/invoke", json={"message": "Do not call tools."})

    assert response.status_code == 401
    assert response.json()["detail"] == "Not authenticated"
    create_agent.assert_not_awaited()


@pytest.mark.asyncio
async def test_agent_failure_logs_no_raw_exception_payload(monkeypatch, caplog):
    agent = Mock()
    agent.ainvoke = AsyncMock(side_effect=RuntimeError("private-payload-fixture"))
    monkeypatch.setattr(unified_agent_api, "create_unified_agent", AsyncMock(return_value=agent))
    record = Mock()
    monkeypatch.setattr(unified_agent_api, "record_run", record)

    with caplog.at_level(logging.ERROR), pytest.raises(HTTPException) as exc:
        await unified_agent_api.invoke_agent(unified_agent_api.AgentRequest(message="fixture prompt"))

    assert exc.value.status_code == 500
    assert exc.value.detail == "Agent execution failed"
    assert "agent_execution_failed error_type=RuntimeError" in caplog.text
    assert "private-payload-fixture" not in caplog.text
    assert "fixture prompt" not in caplog.text
    assert all(item.exc_info is None for item in caplog.records)
    assert record.call_args.kwargs["success"] is False
