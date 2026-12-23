"""Mock-only regressions for workflow outcome and single-use approval reporting."""
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException

from agents import multi_agent_orchestrator as engine
from agents import approval_gate
from api import human_in_the_loop as approval_api


@pytest.mark.asyncio
@pytest.mark.parametrize("answer", ["", "  ", None, {"answer": "wrong type"}])
async def test_invalid_specialist_response_is_failure(monkeypatch, answer):
    monkeypatch.setattr(engine, "generate_response", AsyncMock(return_value=answer))
    result = await engine.run_specialist("research", "fixture")
    assert result["status"] == "failed"
    assert result["answer"] == ""


@pytest.mark.asyncio
async def test_empty_synthesis_falls_back_to_real_findings(monkeypatch):
    monkeypatch.setattr(engine, "generate_response", AsyncMock(return_value=" "))
    result = await engine.synthesis({
        "task": "fixture",
        "results": {"research": {"status": "success", "answer": "Finding"}},
        "traces": [],
    })
    assert result["final_answer"] == "Finding"
    assert result["traces"][-1]["status"] == "fallback"


@pytest.mark.asyncio
@pytest.mark.parametrize("failure,expected", [
    ("none", "success"), ("specialist", "degraded"),
    ("all", "failed"), ("synthesis", "degraded"), ("supervisor", "degraded"),
])
async def test_workflow_outcome(monkeypatch, failure, expected):
    from agents import prompt_resolver

    async def prepare(user, name, role, task):
        return {"prompt": f"Specialist: {name}", "version": None, "checksum": None}

    async def generate(prompt, **kwargs):
        if prompt.startswith("Select specialist"):
            return "invalid routing" if failure == "supervisor" else '["research", "security"]'
        if prompt.startswith("Combine"):
            return "" if failure == "synthesis" else "Final answer"
        if failure == "all" or (failure == "specialist" and "security" in prompt):
            return ""
        return "Finding"

    monkeypatch.setattr(prompt_resolver, "prepare_agent_prompt", prepare)
    monkeypatch.setattr(engine, "generate_response", generate)
    result = await engine.run_multi_agent("fixture")
    assert result["execution_status"] == expected


@pytest.mark.asyncio
@pytest.mark.parametrize("result", [
    None, {}, {"final_answer": "ok"},
    {"execution_status": "failed", "final_answer": "No specialist completed"},
    {"execution_status": "success", "final_answer": " "},
])
async def test_approval_gate_rejects_unsuccessful_result(monkeypatch, result):
    consume = AsyncMock(return_value={"task": "stored", "risk_level": "HIGH"})
    monkeypatch.setattr(approval_gate, "consume_approval", consume)
    monkeypatch.setattr(approval_gate, "run_multi_agent", AsyncMock(return_value=result))
    with pytest.raises(approval_gate.ApprovedWorkflowFailed):
        await approval_gate.execute_approved_workflow("id", "owner")
    consume.assert_awaited_once_with("id", "owner")


@pytest.mark.asyncio
@pytest.mark.parametrize("status,event", [
    ("success", "approval_execution_completed"),
    ("degraded", "approval_execution_degraded"),
    ("failed", "approval_execution_failed"),
])
async def test_approval_api_audits_actual_outcome(monkeypatch, status, event):
    monkeypatch.setattr(approval_api, "initialize_store", AsyncMock())
    audit = AsyncMock()
    monkeypatch.setattr(approval_api, "save_audit_event", audit)
    if status == "failed":
        monkeypatch.setattr(approval_api, "execute_approved_workflow",
                            AsyncMock(side_effect=approval_gate.ApprovedWorkflowFailed()))
        with pytest.raises(HTTPException) as exc:
            await approval_api.execute_workflow(approval_api.ExecutionRequest(approval_id="id"),
                                                SimpleNamespace(id="owner"))
        assert exc.value.status_code == 502
        assert "approval consumed" in exc.value.detail
    else:
        monkeypatch.setattr(approval_api, "execute_approved_workflow", AsyncMock(return_value={
            "approval_consumed": True,
            "workflow": {"execution_status": status, "final_answer": "answer"},
        }))
        result = await approval_api.execute_workflow(approval_api.ExecutionRequest(approval_id="id"),
                                                     SimpleNamespace(id="owner"))
        assert result["workflow"]["execution_status"] == status
    assert [call.args[0] for call in audit.await_args_list] == ["approval_execution_requested", event]
