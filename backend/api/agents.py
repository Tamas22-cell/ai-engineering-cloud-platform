import asyncio
from time import perf_counter
import structlog
from openai import AuthenticationError, PermissionDeniedError, RateLimitError, APIConnectionError, APIStatusError

from agents.gpt_tool_agent import run_gpt_tool_agent
from agents.execution_contract import extract_agent_result
from fastapi import Depends, HTTPException
from core.config import settings
from core.dependencies import get_current_user
from core.rate_limit import rate_limit
from agents.llm_agent import llm_agent
from fastapi import APIRouter
from pydantic import BaseModel, Field

from agents.basic_agent import agent


router = APIRouter(prefix="/agents", tags=["agents"])
logger = structlog.get_logger()


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)


class ChatResponse(BaseModel):
    response: str


@router.post("/chat", response_model=ChatResponse, dependencies=[Depends(rate_limit(10))])
async def chat(
    data: ChatRequest,
    user=Depends(get_current_user),
):
    result = await agent.ainvoke({
        "message": data.message,
        "response": "",
    })
    return ChatResponse(response=result["response"])

@router.post("/llm-chat", response_model=ChatResponse, dependencies=[Depends(rate_limit(10))])
async def llm_chat(
    data: ChatRequest,
    user = Depends(get_current_user),
):
    provider = settings.llm_provider.lower()
    provider_name = "Hugging Face" if provider == "huggingface" else "OpenAI"
    credential_name = "HF_TOKEN" if provider == "huggingface" else "OPENAI_API_KEY"
    try:
        result = await asyncio.wait_for(
            llm_agent.ainvoke({
                "message": data.message,
                "response": "",
            }),
            timeout=30,
        )
        return ChatResponse(response=result["response"])
    except AuthenticationError:
        logger.error("llm_agent_auth_failed", provider=provider)
        raise HTTPException(
            status_code=503,
            detail=f"{provider_name} authentication failed. Check {credential_name} on Render.",
        )
    except PermissionDeniedError:
        logger.error("llm_agent_permission_denied", provider=provider)
        raise HTTPException(
            status_code=503,
            detail=f"{provider_name} does not permit this model or operation.",
        )
    except RateLimitError:
        logger.warning("llm_agent_rate_limited", provider=provider)
        raise HTTPException(
            status_code=503,
            detail=f"{provider_name} rate limit or API quota reached. Check provider billing and usage.",
        )
    except APIConnectionError:
        logger.error("llm_agent_connection_error", provider=provider)
        raise HTTPException(
            status_code=503,
            detail=f"Cannot connect to {provider_name} API.",
        )
    except APIStatusError as exc:
        logger.error(
            "llm_agent_api_status",
            provider=provider,
            status_code=exc.status_code,
        )
        raise HTTPException(
            status_code=503,
            detail=f"{provider_name} API returned HTTP {exc.status_code}.",
        )
    except RuntimeError:
        logger.error("llm_agent_not_configured", provider=provider)
        raise HTTPException(
            status_code=503,
            detail=f"Configure {credential_name} on Render.",
        )
    except TimeoutError:
        logger.warning("llm_agent_timeout", timeout_seconds=30)
        raise HTTPException(status_code=504, detail="LLM request timed out")
    except Exception as exc:
        logger.error("llm_agent_failure", error_type=type(exc).__name__)
        raise HTTPException(
            status_code=503,
            detail="LLM service unavailable",
        )

@router.post("/tool-chat", response_model=ChatResponse, dependencies=[Depends(rate_limit(10))])
async def tool_chat(
    data: ChatRequest,
    user = Depends(get_current_user),
):
    try:
        result = await asyncio.wait_for(run_gpt_tool_agent(data.message), timeout=30)
        answer, _ = extract_agent_result(result)
        return ChatResponse(response=answer)
    except TimeoutError:
        logger.warning("tool_agent_timeout", timeout_seconds=30)
        raise HTTPException(status_code=504, detail="AI tool request timed out")
    except Exception as exc:
        from langgraph.errors import GraphRecursionError

        if isinstance(exc, GraphRecursionError):
            logger.warning("tool_agent_step_limit")
            raise HTTPException(
                status_code=429,
                detail="Agent step limit exceeded",
            )

        logger.error("tool_agent_failure", error_type=type(exc).__name__)
        raise HTTPException(
            status_code=503,
            detail="AI tool service unavailable",
        )
from uuid import UUID, uuid4
from agents.planner_executor_reviewer import run_planner_executor_reviewer
from agents.postgres_memory import load_history, complete_workflow_run, record_workflow_run, list_workflow_runs


class WorkflowRequest(BaseModel):
    task: str = Field(min_length=1, max_length=4000)
    thread_id: UUID | None = None


class WorkflowResponse(BaseModel):
    thread_id: UUID
    response: str
    plan: str
    execution: str
    review: str
    duration_ms: float
    step_timings_ms: dict[str, float] = Field(default_factory=dict)


class WorkflowRunRead(BaseModel):
    id: UUID
    thread_id: UUID
    task: str
    status: str
    duration_ms: float
    step_timings: dict[str, float]
    created_at: str


@router.get("/workflow/runs", response_model=list[WorkflowRunRead])
async def workflow_runs(user=Depends(get_current_user)):
    try:
        runs = await list_workflow_runs(str(user.id))
        return [{**run, "created_at": run["created_at"].isoformat()} for run in runs]
    except Exception as exc:
        logger.error("agent_workflow_history_failed", error_type=type(exc).__name__)
        raise HTTPException(status_code=503, detail="Workflow history unavailable")


@router.post("/workflow", response_model=WorkflowResponse, dependencies=[Depends(rate_limit(5))])
async def workflow_chat(
    data: WorkflowRequest,
    user=Depends(get_current_user),
):
    thread_id = data.thread_id or uuid4()
    started = perf_counter()

    try:
        previous_history = await load_history(str(user.id), str(thread_id))
        result = await asyncio.wait_for(
            run_planner_executor_reviewer(
                task=data.task,
                thread_id=str(thread_id),
                history=previous_history,
            ),
            timeout=120,
        )
        duration_ms = round((perf_counter() - started) * 1000, 2)
        # Validate the response before committing history and success evidence.
        response = WorkflowResponse(
            thread_id=thread_id,
            response=result["final_answer"],
            plan=result["plan"],
            execution=result["execution"],
            review=result["review"],
            duration_ms=duration_ms,
            step_timings_ms=result.get("step_timings_ms", {}),
        )
        await complete_workflow_run(
            str(user.id), str(thread_id), data.task, response.response,
            duration_ms, response.step_timings_ms,
        )
        logger.info("agent_workflow_completed", thread_id=str(thread_id), duration_ms=duration_ms)
        return response
    except TimeoutError:
        await _record_failed_workflow(user, thread_id, data.task, "timeout", started)
        logger.warning("agent_workflow_timeout", thread_id=str(thread_id), timeout_seconds=120)
        raise HTTPException(status_code=504, detail="AI workflow timed out after 120 seconds")
    except Exception as exc:
        await _record_failed_workflow(user, thread_id, data.task, "failed", started)
        logger.error("agent_workflow_failed", thread_id=str(thread_id), error_type=type(exc).__name__)
        raise HTTPException(status_code=503, detail="AI workflow unavailable")


async def _record_failed_workflow(user, thread_id, task: str, status: str, started: float) -> None:
    """Best-effort telemetry must never hide the original workflow error."""
    try:
        await record_workflow_run(
            str(user.id), str(thread_id), task, status,
            round((perf_counter() - started) * 1000, 2), {},
        )
    except Exception as exc:
        logger.error("agent_workflow_failure_record_failed", error_type=type(exc).__name__)
