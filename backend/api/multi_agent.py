from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from core.dependencies import get_current_user
from core.rbac import require_role
from core.rate_limit import rate_limit
from agents.multi_agent_orchestrator import AGENTS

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

