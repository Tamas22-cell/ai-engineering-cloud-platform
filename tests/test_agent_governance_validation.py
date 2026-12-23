"""Regression coverage for agent and governance request contracts."""
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from pydantic import ValidationError
from fastapi import HTTPException

from api.unified_agent import AgentRequest
from api.human_in_the_loop import ApprovalRequest, ApprovalDecision
from api.prompt_management import CompareRequest
from api.multi_agent import MultiAgentRequest, multi_agent_run
from agents import approval_gate


@pytest.mark.parametrize("message", ["", "   ", "x" * 4001])
def test_invalid_agent_message(message):
    with pytest.raises(ValidationError):
        AgentRequest(message=message)


@pytest.mark.parametrize("task", ["", "   ", "x" * 4001])
def test_invalid_approval_task(task):
    with pytest.raises(ValidationError):
        ApprovalRequest(task=task)


@pytest.mark.parametrize("approved", ["true", "false", 1, 0, None])
def test_approval_decision_requires_json_boolean(approved):
    with pytest.raises(ValidationError):
        ApprovalDecision(approval_id="test-id", approved=approved)


def test_valid_approval_decision():
    assert ApprovalDecision(approval_id="test-id", approved=True).approved is True
    assert ApprovalDecision(approval_id="test-id", approved=False).approved is False


@pytest.mark.parametrize("changes", [{"version_b": 1}, {"role": " "}, {"task": " "}])
def test_invalid_prompt_comparison(changes):
    payload = dict(name="research_agent", version_a=1, version_b=2, role="research", task="compare")
    payload.update(changes)
    with pytest.raises(ValidationError):
        CompareRequest(**payload)


@pytest.mark.asyncio
async def test_direct_multi_agent_run_denied_even_for_admin():
    with pytest.raises(HTTPException) as exc:
        await multi_agent_run(MultiAgentRequest(task="test"), user=SimpleNamespace(id="user", role="admin"))
    assert exc.value.status_code == 403
    assert "Human approval required" in exc.value.detail


@pytest.mark.asyncio
async def test_unavailable_or_consumed_approval_never_runs_agent(monkeypatch):
    consume = AsyncMock(return_value=None)
    run = AsyncMock()
    monkeypatch.setattr(approval_gate, "consume_approval", consume)
    monkeypatch.setattr(approval_gate, "run_multi_agent", run)
    with pytest.raises(approval_gate.ApprovalRequiredError):
        await approval_gate.execute_approved_workflow("approval-id", "owner-id")
    consume.assert_awaited_once_with("approval-id", "owner-id")
    run.assert_not_awaited()


@pytest.mark.asyncio
async def test_approved_execution_uses_stored_task_and_owner(monkeypatch):
    consume = AsyncMock(return_value={"task": "stored task", "risk_level": "HIGH"})
    run = AsyncMock(return_value={"final_answer": "ok", "execution_status": "success"})
    monkeypatch.setattr(approval_gate, "consume_approval", consume)
    monkeypatch.setattr(approval_gate, "run_multi_agent", run)
    result = await approval_gate.execute_approved_workflow("approval-id", "owner-id")
    consume.assert_awaited_once_with("approval-id", "owner-id")
    run.assert_awaited_once_with("stored task", user_id="owner-id")
    assert result["approval_consumed"] is True
