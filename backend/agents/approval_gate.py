
from agents.approval_store import consume_approval
from agents.multi_agent_orchestrator import run_multi_agent


class ApprovalRequiredError(PermissionError):
    pass


class ApprovedWorkflowFailed(RuntimeError):
    """The approval was consumed but execution did not produce an answer."""


async def execute_approved_workflow(
    approval_id: str,
    user_id: str,
) -> dict:

    approval = await consume_approval(
        approval_id,
        user_id,
    )

    if approval is None:
        raise ApprovalRequiredError(
            "Valid unused human approval required"
        )

    try:
        result = await run_multi_agent(approval["task"], user_id=user_id)
    except Exception:
        raise ApprovedWorkflowFailed("Approved workflow failed") from None
    if (not isinstance(result, dict)
            or result.get("execution_status") not in ("success", "degraded")
            or not isinstance(result.get("final_answer"), str)
            or not result["final_answer"].strip()):
        raise ApprovedWorkflowFailed("Approved workflow failed")

    return {
        "approval_id": approval_id,
        "approval_status": "APPROVED",
        "approval_consumed": True,
        "risk_level": approval["risk_level"],
        "workflow": result,
    }
