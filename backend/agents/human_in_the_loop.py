
import re

from datetime import datetime, timedelta, timezone
from enum import Enum
from uuid import uuid4


class RiskLevel(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class ApprovalStatus(str, Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"


RISK_RULES = {
    RiskLevel.CRITICAL: (
        "delete database",
        "drop table",
        "transfer funds",
        "private key",
        "production deployment",
        "disable authentication",
    ),
    RiskLevel.HIGH: (
        "execute command",
        "modify permissions",
        "deploy",
        "transaction",
        "smart contract",
        "delete",
        "execute code",
    ),
    RiskLevel.MEDIUM: (
        "update",
        "modify",
        "write",
        "generate code",
        "external api",
    ),
}


def classify_risk(task: str) -> RiskLevel:
    normalized = task.lower()

    for level, keywords in RISK_RULES.items():
        for keyword in keywords:
            if re.search(
                rf"\b{re.escape(keyword)}\b",
                normalized,
            ):
                return level

    return RiskLevel.LOW


def create_approval_request(
    task: str,
    user_id: str,
    timeout_minutes: int = 15,
) -> dict:
    if not task.strip() or not user_id:
        raise ValueError("Task and user ID are required")

    if timeout_minutes <= 0:
        raise ValueError("Invalid approval timeout")

    now = datetime.now(timezone.utc)

    return {
        "approval_id": str(uuid4()),
        "user_id": user_id,
        "task": task,
        "risk_level": classify_risk(task).value,
        "status": ApprovalStatus.PENDING.value,
        "created_at": now.isoformat(),
        "expires_at": (
            now + timedelta(minutes=timeout_minutes)
        ).isoformat(),
        "decided_at": None,
        "decision_reason": None,
    }


def apply_decision(
    approval: dict,
    user_id: str,
    approved: bool,
    reason: str = "",
) -> dict:
    if approval["user_id"] != user_id:
        raise PermissionError("Approval access denied")

    if approval["status"] != ApprovalStatus.PENDING.value:
        raise ValueError("Approval already resolved")

    now = datetime.now(timezone.utc)
    result = dict(approval)

    if now >= datetime.fromisoformat(approval["expires_at"]):
        result["status"] = ApprovalStatus.EXPIRED.value
        return result

    result["status"] = (
        ApprovalStatus.APPROVED.value
        if approved
        else ApprovalStatus.REJECTED.value
    )

    result["decided_at"] = now.isoformat()
    result["decision_reason"] = reason

    return result


def can_execute(approval: dict, user_id: str) -> bool:
    return (
        approval["user_id"] == user_id
        and approval["status"] == ApprovalStatus.APPROVED.value
        and datetime.now(timezone.utc)
        < datetime.fromisoformat(approval["expires_at"])
    )
