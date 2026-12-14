
from agents.approval_store import consume_approval
from agents.multi_agent_orchestrator import run_multi_agent


class ApprovalRequiredError(PermissionError):
    pass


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

    result = await run_multi_agent(
        approval["task"], user_id=user_id
    )

    return {
        "approval_id": approval_id,
        "approval_status": "APPROVED",
        "approval_consumed": True,
        "risk_level": approval["risk_level"],
        "workflow": result,
    }
