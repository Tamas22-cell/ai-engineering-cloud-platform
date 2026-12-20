import structlog
from agents.postgres_memory import record_workflow_run

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from core.dependencies import get_current_user
from core.rbac import require_role
from core.rate_limit import rate_limit
from agents.multi_agent_orchestrator import (
    AGENTS,
    run_multi_agent,
)

router = APIRouter(
    prefix="/multi-agent",
    tags=["multi-agent"],
)


class MultiAgentRequest(BaseModel):
    task: str = Field(min_length=1, max_length=4000)


@router.get("/status")
async def multi_agent_status(
    user=Depends(get_current_user),
):
    return {
        "status": "configured",
        "engine": "LangGraph",
        "version": "1.0.0",
        "agents": list(AGENTS.keys()),
        "parallel_execution": True,
        "dynamic_routing": True,
        "execution_tracing": True,
    }


@router.post(
    "/run",
    dependencies=[Depends(rate_limit(5))],
)
async def multi_agent_run(
    data: MultiAgentRequest,
    user=Depends(require_role("admin", "developer")),
):
    raise HTTPException(
        status_code=403,
        detail="Human approval required. Use /approvals/request and /approvals/execute."
    )

    result = await run_multi_agent(data.task)

    timings = {
        trace["agent"]: trace["duration_ms"]
        for trace in result["traces"]
    }

    statuses = [t["status"] for t in result["traces"]]

    status = (
        "failed" if statuses[-1] == "failed"
        else "partial" if any(s != "success" for s in statuses)
        else "success"
    )

    try:
        await record_workflow_run(
            user_id=str(user.id),
            thread_id=result["run_id"],
            task=data.task,
            status=status,
            duration_ms=result["total_duration_ms"],
            step_timings=timings,
        )
        result["persisted"] = True

    except Exception as exc:
        structlog.get_logger().warning(
            "multi_agent_persistence_failed",
            error=type(exc).__name__,
        )
        result["persisted"] = False

    return result
