import asyncio
import logging
import time

from agents.execution_contract import extract_agent_result, AgentResultError
from agents.monitoring_auth import require_monitoring_key
from agents.unified_agent import create_unified_agent
from agents.monitoring import record_run, get_metrics
from core.dependencies import get_current_user
from core.rate_limit import rate_limit
from core.rbac import require_role
from fastapi import APIRouter, HTTPException, Depends
from langchain_core.messages import HumanMessage
from pydantic import BaseModel, Field, field_validator

router = APIRouter(prefix="/agent", tags=["Unified AI Agent"])
logger = logging.getLogger(__name__)


class AgentRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)

    @field_validator("message")
    @classmethod
    def reject_blank_message(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Message must not be blank")
        return value


async def require_agent_access(
    user=Depends(get_current_user),
    _rate_limit=Depends(rate_limit(5)),
):
    return user


@router.post("/invoke", dependencies=[Depends(require_agent_access)])
async def invoke_agent(request: AgentRequest):
    start = time.perf_counter()
    tools_used = []
    success = False

    async def execute():
        agent = await create_unified_agent()
        return await agent.ainvoke(
            {"messages": [HumanMessage(content=request.message)]},
            config={"recursion_limit": 6},
        )

    try:
        # Includes MCP discovery and every graph step, not just one provider call.
        result = await asyncio.wait_for(execute(), timeout=150)
        answer, tools_used = extract_agent_result(result)
        success = True
        return {"response": answer, "tools_used": tools_used}

    except TimeoutError:
        logger.warning("agent_execution_timeout")
        raise HTTPException(status_code=504, detail="Agent execution timed out") from None
    except AgentResultError:
        logger.warning("agent_result_invalid")
        raise HTTPException(status_code=502, detail="Agent returned an incomplete or failed result") from None
    except Exception as exc:
        # Upstream exception messages and tracebacks may include user input or secrets.
        logger.error("agent_execution_failed error_type=%s", type(exc).__name__)
        raise HTTPException(status_code=500, detail="Agent execution failed") from None

    finally:
        try:
            record_run(
                duration_ms=(time.perf_counter() - start) * 1000,
                tools_used=tools_used,
                success=success,
            )
        except Exception as exc:
            # Telemetry must not override a response or its original error.
            logger.warning("agent_monitoring_failed error_type=%s", type(exc).__name__)


@router.get("/metrics", dependencies=[Depends(require_monitoring_key)])
async def agent_metrics():
    return get_metrics()


@router.get("/metrics/admin", dependencies=[Depends(require_role("admin"))])
async def admin_agent_metrics():
    """Global process-local metrics; only authenticated administrators."""
    return get_metrics()
