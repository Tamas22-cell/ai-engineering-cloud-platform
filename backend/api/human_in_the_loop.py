from core.audit import save_audit_event


from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, StrictBool, field_validator

from core.dependencies import get_current_user
from core.rbac import require_role
from core.rate_limit import rate_limit

from agents.approval_store import (
    initialize_store,
    save_approval,
    list_approvals,
    decide_approval,
)

from agents.approval_gate import (
    execute_approved_workflow,
    ApprovalRequiredError,
    ApprovedWorkflowFailed,
)


router = APIRouter(
    prefix="/approvals",
    tags=["human-in-the-loop"],
)


class ApprovalRequest(BaseModel):
    task: str = Field(min_length=1, max_length=4000)

    @field_validator("task")
    @classmethod
    def reject_blank_task(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Task must not be blank")
        return value


class ApprovalDecision(BaseModel):
    approval_id: str = Field(min_length=1, max_length=36)
    approved: StrictBool
    reason: str = Field(default="", max_length=1000)


class ExecutionRequest(BaseModel):
    approval_id: str = Field(min_length=1, max_length=36)


@router.post(
    "/request",
    dependencies=[Depends(rate_limit(10))],
)
async def request_approval(
    data: ApprovalRequest,
    user=Depends(require_role("admin", "developer")),
):
    result = await save_approval(data.task, str(user.id))
    await save_audit_event("approval_requested", str(user.id))
    return result


@router.get("/list")
async def approval_history(
    user=Depends(get_current_user),
):
    return await list_approvals(str(user.id))


@router.post(
    "/decide",
    dependencies=[Depends(rate_limit(10))],
)
async def approval_decision(
    data: ApprovalDecision,
    user=Depends(require_role("admin", "developer")),
):
    await initialize_store()

    result = await decide_approval(
        data.approval_id,
        str(user.id),
        data.approved,
        data.reason,
    )

    if result is None:
        raise HTTPException(
            status_code=409,
            detail="Approval unavailable or already resolved",
        )

    await save_audit_event(
        "approval_approved" if data.approved else "approval_rejected",
        str(user.id),
    )
    return result


@router.post(
    "/execute",
    dependencies=[Depends(rate_limit(5))],
)
async def execute_workflow(
    data: ExecutionRequest,
    user=Depends(require_role("admin", "developer")),
):
    await initialize_store()

    try:
        await save_audit_event('approval_execution_requested', str(user.id))
        result = await execute_approved_workflow(
            data.approval_id,
            str(user.id),
        )

        event = ('approval_execution_degraded' if result['workflow']['execution_status'] == 'degraded'
                 else 'approval_execution_completed')
        await save_audit_event(event, str(user.id))
        return result

    except ApprovedWorkflowFailed:
        await save_audit_event('approval_execution_failed', str(user.id))
        raise HTTPException(status_code=502, detail='Approved workflow failed; approval consumed. Request a new approval to retry.') from None

    except ApprovalRequiredError:
        await save_audit_event('approval_execution_denied', str(user.id))
        raise HTTPException(
            status_code=403,
            detail="Valid unused human approval required",
        )
