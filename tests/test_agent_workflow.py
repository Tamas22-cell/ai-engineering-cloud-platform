import pytest
from unittest.mock import AsyncMock
from langchain_core.messages import AIMessage

from agents import planner_executor_reviewer as workflow


@pytest.mark.asyncio
async def test_planner_executor_reviewer(monkeypatch):
    mock_llm = AsyncMock(
        side_effect=["Tesztterv", "Ellenőrzött végső válasz"]
    )
    mock_executor = AsyncMock(
        return_value={
            "messages": [
                AIMessage(content="Végrehajtás sikeres")
            ]
        }
    )

    monkeypatch.setattr(workflow, "generate_response", mock_llm)
    monkeypatch.setattr(workflow, "run_gpt_tool_agent", mock_executor)

    result = await workflow.run_planner_executor_reviewer(
        task="Tesztfeladat",
        thread_id="workflow-test-001",
    )

    assert result["plan"] == "Tesztterv"
    assert result["execution"] == "Végrehajtás sikeres"
    assert result["final_answer"] == "Ellenőrzött végső válasz"

    assert mock_llm.await_count == 2
    mock_executor.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize("status", ["failed", "timeout"])
async def test_failed_workflow_recording_is_best_effort(monkeypatch, status):
    """A telemetry outage must not replace the original workflow failure."""
    from types import SimpleNamespace
    from uuid import uuid4
    from api import agents

    record = AsyncMock(side_effect=RuntimeError("database unavailable"))
    monkeypatch.setattr(agents, "record_workflow_run", record)

    await agents._record_failed_workflow(
        SimpleNamespace(id=uuid4()), uuid4(), "Tesztfeladat", status, 0.0
    )
    record.assert_awaited_once()
    assert record.await_args.args[3] == status


@pytest.mark.asyncio
async def test_workflow_timeout_is_recorded(monkeypatch):
    from types import SimpleNamespace
    from uuid import uuid4
    from fastapi import HTTPException
    from api import agents

    monkeypatch.setattr(agents, "load_history", AsyncMock(return_value=[]))
    monkeypatch.setattr(agents, "run_planner_executor_reviewer", AsyncMock(side_effect=TimeoutError))
    monkeypatch.setattr(agents, "record_workflow_run", AsyncMock())

    with pytest.raises(HTTPException) as error:
        await agents.workflow_chat(
            agents.WorkflowRequest(task="Timeout teszt"), SimpleNamespace(id=uuid4())
        )
    assert error.value.status_code == 504
    assert agents.record_workflow_run.await_args.args[3] == "timeout"


@pytest.mark.asyncio
async def test_workflow_failure_is_recorded(monkeypatch):
    from types import SimpleNamespace
    from uuid import uuid4
    from fastapi import HTTPException
    from api import agents

    monkeypatch.setattr(agents, "load_history", AsyncMock(return_value=[]))
    monkeypatch.setattr(
        agents, "run_planner_executor_reviewer",
        AsyncMock(side_effect=RuntimeError("simulated agent failure")),
    )
    monkeypatch.setattr(agents, "record_workflow_run", AsyncMock())

    with pytest.raises(HTTPException) as error:
        await agents.workflow_chat(
            agents.WorkflowRequest(task="Failure teszt"), SimpleNamespace(id=uuid4())
        )
    assert error.value.status_code == 503
    assert agents.record_workflow_run.await_args.args[3] == "failed"


@pytest.mark.asyncio
async def test_no_shared_checkpoint_or_implicit_thread_history(monkeypatch):
    llm = AsyncMock(side_effect=["first plan","first answer","second plan","second answer"])
    monkeypatch.setattr(workflow,"generate_response",llm)
    monkeypatch.setattr(workflow,"run_gpt_tool_agent",AsyncMock(return_value={"messages":[AIMessage(content="done")]}))
    assert workflow.planner_executor_reviewer.checkpointer is None
    await workflow.run_planner_executor_reviewer("private marker",thread_id="same-thread")
    second = await workflow.run_planner_executor_reviewer("other owner",thread_id="same-thread")
    assert "private marker" not in llm.await_args_list[2].args[0]
    assert [h["content"] for h in second["history"] if h["role"]=="user"] == ["other owner"]


@pytest.mark.asyncio
@pytest.mark.parametrize("kind",["unfinished","tool_error","nonfinal"])
async def test_executor_rejects_failed_or_incomplete_tool_execution(monkeypatch,kind):
    from agents.execution_contract import AgentResultError
    from langchain_core.messages import ToolMessage
    messages = [AIMessage(content="earlier answer")]
    if kind == "unfinished":
        messages.append(AIMessage(content="waiting",tool_calls=[{"name":"fixture","args":{},"id":"1","type":"tool_call"}]))
    elif kind == "tool_error":
        messages.extend([ToolMessage(content="error",name="fixture",tool_call_id="1",status="error"),AIMessage(content="incorrect success")])
    else:
        messages.append(ToolMessage(content="result",name="fixture",tool_call_id="1"))
    monkeypatch.setattr(workflow,"generate_response",AsyncMock(return_value="plan"))
    monkeypatch.setattr(workflow,"run_gpt_tool_agent",AsyncMock(return_value={"messages":messages}))
    with pytest.raises(AgentResultError):
        await workflow.run_planner_executor_reviewer("fixture")


@pytest.mark.asyncio
async def test_workflow_commits_validated_turn_not_stale_history(monkeypatch):
    from api import agents
    from types import SimpleNamespace
    from uuid import uuid4
    uid, tid = uuid4(), uuid4()
    commit = AsyncMock()
    monkeypatch.setattr(agents,"load_history",AsyncMock(return_value=[]))
    monkeypatch.setattr(agents,"run_planner_executor_reviewer",AsyncMock(return_value={
        "final_answer":"answer","plan":"plan","execution":"execution","review":"review",
        "history":[{"role":"user","content":"stale snapshot"}],
    }))
    monkeypatch.setattr(agents,"complete_workflow_run",commit)
    response = await agents.workflow_chat(agents.WorkflowRequest(task="new task",thread_id=tid),SimpleNamespace(id=uid))
    assert response.response == "answer"
    assert commit.await_args.args[:4] == (str(uid),str(tid),"new task","answer")


@pytest.mark.asyncio
async def test_invalid_workflow_response_is_not_committed(monkeypatch):
    from api import agents
    from types import SimpleNamespace
    from uuid import uuid4
    from fastapi import HTTPException
    commit = AsyncMock()
    monkeypatch.setattr(agents,"load_history",AsyncMock(return_value=[]))
    monkeypatch.setattr(agents,"run_planner_executor_reviewer",AsyncMock(return_value={"final_answer":"answer"}))
    monkeypatch.setattr(agents,"complete_workflow_run",commit)
    monkeypatch.setattr(agents,"record_workflow_run",AsyncMock())
    with pytest.raises(HTTPException) as exc:
        await agents.workflow_chat(agents.WorkflowRequest(task="invalid result"),SimpleNamespace(id=uuid4()))
    assert exc.value.status_code == 503
    commit.assert_not_awaited()
    assert agents.record_workflow_run.await_args.args[3] == "failed"
