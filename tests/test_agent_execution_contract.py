"""Offline execution-contract regressions: no live LLM, MCP or quantum jobs."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import HTTPException
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from pydantic import ValidationError

from agents.execution_contract import extract_agent_result, AgentResultError
from api import unified_agent as unified
from api import quantum


@pytest.mark.parametrize("result", [
    None, {}, {"messages": []},
    {"messages": [HumanMessage(content="not an answer")]},
    {"messages": [AIMessage(content="   ")]},
    {"messages": [AIMessage(content="", tool_calls=[{"name":"fixture","args":{},"id":"1","type":"tool_call"}])]},
    {"messages": [ToolMessage(content="failed", tool_call_id="1", name="fixture", status="error"), AIMessage(content="done")]},
    {"messages": [AIMessage(content=[{"type":"reasoning","text":"not an answer"}])]},
])
def test_invalid_result_is_not_success(result):
    with pytest.raises(AgentResultError):
        extract_agent_result(result)


def test_valid_final_text_and_tool_names():
    result = {"messages": [
        ToolMessage(content="2", tool_call_id="1", name="fixture"),
        AIMessage(content=[{"type":"text","text":"Answer"}]),
    ]}
    assert extract_agent_result(result) == ("Answer", ["fixture"])


@pytest.mark.asyncio
async def test_unified_discovery_timeout_records_failure(monkeypatch):
    monkeypatch.setattr(unified, "create_unified_agent", AsyncMock(side_effect=TimeoutError()))
    record = Mock()
    monkeypatch.setattr(unified, "record_run", record)
    with pytest.raises(HTTPException) as exc:
        await unified.invoke_agent(unified.AgentRequest(message="fixture"))
    assert exc.value.status_code == 504
    assert record.call_args.kwargs["success"] is False


@pytest.mark.asyncio
async def test_unified_invalid_result_records_failure(monkeypatch):
    agent = SimpleNamespace(ainvoke=AsyncMock(return_value={"messages":[AIMessage(content="")]}))
    monkeypatch.setattr(unified, "create_unified_agent", AsyncMock(return_value=agent))
    record = Mock()
    monkeypatch.setattr(unified, "record_run", record)
    with pytest.raises(HTTPException) as exc:
        await unified.invoke_agent(unified.AgentRequest(message="fixture"))
    assert exc.value.status_code == 502
    assert record.call_args.kwargs["success"] is False


@pytest.mark.asyncio
async def test_monitoring_failure_does_not_override_valid_response(monkeypatch):
    agent = SimpleNamespace(ainvoke=AsyncMock(return_value={"messages":[AIMessage(content="ok")]}))
    monkeypatch.setattr(unified, "create_unified_agent", AsyncMock(return_value=agent))
    monkeypatch.setattr(unified, "record_run", Mock(side_effect=RuntimeError("fixture")))
    assert await unified.invoke_agent(unified.AgentRequest(message="fixture")) == {"response":"ok","tools_used":[]}


@pytest.mark.asyncio
async def test_cancelled_execution_is_not_success(monkeypatch):
    monkeypatch.setattr(unified, "create_unified_agent", AsyncMock(side_effect=asyncio.CancelledError()))
    record = Mock()
    monkeypatch.setattr(unified, "record_run", record)
    with pytest.raises(asyncio.CancelledError):
        await unified.invoke_agent(unified.AgentRequest(message="fixture"))
    assert record.call_args.kwargs["success"] is False


@pytest.mark.parametrize("task", ["   ", " a "])
def test_quantum_blank_task_rejected(task):
    with pytest.raises(ValidationError):
        quantum.QuantumAgentRequest(task=task)


@pytest.mark.asyncio
@pytest.mark.parametrize("failure,code", [(TimeoutError(),504),(RuntimeError("fixture-private"),503)])
async def test_quantum_provider_failure_is_sanitized(monkeypatch,failure,code):
    monkeypatch.setattr(quantum, "ollama_quantum_agent", SimpleNamespace(ainvoke=AsyncMock(side_effect=failure)))
    with pytest.raises(HTTPException) as exc:
        await quantum.quantum_agent(quantum.QuantumAgentRequest(task="fixture"))
    assert exc.value.status_code == code
    assert "fixture-private" not in exc.value.detail


@pytest.mark.asyncio
async def test_quantum_rejects_empty_response(monkeypatch):
    monkeypatch.setattr(quantum, "ollama_quantum_agent", SimpleNamespace(ainvoke=AsyncMock(return_value={"messages":[]})))
    with pytest.raises(HTTPException) as exc:
        await quantum.quantum_agent(quantum.QuantumAgentRequest(task="fixture"))
    assert exc.value.status_code == 502


@pytest.mark.asyncio
async def test_quantum_success_preserves_response_contract(monkeypatch):
    monkeypatch.setattr(quantum, "ollama_quantum_agent", SimpleNamespace(ainvoke=AsyncMock(return_value={"messages":[AIMessage(content="ok")]})))
    result = await quantum.quantum_agent(quantum.QuantumAgentRequest(task="fixture"))
    assert result == {"status":"success","model":quantum.QUANTUM_MODEL,"answer":"ok","tools_used":[]}
