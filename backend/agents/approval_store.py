from datetime import datetime

from sqlalchemy import text

from core.database import engine
from agents.schema_mode import allow_runtime_agent_ddl
from agents.human_in_the_loop import create_approval_request


CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS agent_approvals (
    approval_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    task TEXT NOT NULL,
    risk_level TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    decided_at TIMESTAMPTZ,
    decision_reason TEXT,
    consumed_at TIMESTAMPTZ
)
"""


async def initialize_store():
    if allow_runtime_agent_ddl():
        async with engine.begin() as conn:
            await conn.execute(text(CREATE_TABLE))


async def save_approval(task: str, user_id: str):
    approval = create_approval_request(task, user_id)

    async with engine.begin() as conn:
        if allow_runtime_agent_ddl():
            await conn.execute(text(CREATE_TABLE))

        await conn.execute(text("""
            INSERT INTO agent_approvals (
                approval_id, user_id, task,
                risk_level, status, created_at, expires_at
            )
            VALUES (
                :approval_id, :user_id, :task,
                :risk_level, :status,
                CAST(:created_at AS TIMESTAMPTZ),
                CAST(:expires_at AS TIMESTAMPTZ)
            )
        """), {
            **approval,
            "created_at": datetime.fromisoformat(approval["created_at"]),
            "expires_at": datetime.fromisoformat(approval["expires_at"]),
        })

    return approval


async def list_approvals(user_id: str):
    async with engine.begin() as conn:
        if allow_runtime_agent_ddl():
            await conn.execute(text(CREATE_TABLE))

        await conn.execute(text("""
            UPDATE agent_approvals
            SET status = 'EXPIRED'
            WHERE user_id = :user_id
              AND status IN ('PENDING', 'APPROVED')
              AND consumed_at IS NULL
              AND expires_at <= NOW()
        """), {"user_id": user_id})

        result = await conn.execute(text("""
            SELECT *
            FROM agent_approvals
            WHERE user_id = :user_id
            ORDER BY created_at DESC
            LIMIT 50
        """), {"user_id": user_id})

        return [dict(row) for row in result.mappings().all()]


async def decide_approval(
    approval_id: str,
    user_id: str,
    approved: bool,
    reason: str = "",
):
    async with engine.begin() as conn:
        await conn.execute(text("""
            UPDATE agent_approvals
            SET status = 'EXPIRED'
            WHERE approval_id = :approval_id
              AND user_id = :user_id
              AND status = 'PENDING'
              AND expires_at <= NOW()
        """), {
            "approval_id": approval_id,
            "user_id": user_id,
        })

        result = await conn.execute(text("""
            UPDATE agent_approvals
            SET status = :status,
                decided_at = NOW(),
                decision_reason = :reason
            WHERE approval_id = :approval_id
              AND user_id = :user_id
              AND status = 'PENDING'
              AND expires_at > NOW()
            RETURNING *
        """), {
            "approval_id": approval_id,
            "user_id": user_id,
            "status": "APPROVED" if approved else "REJECTED",
            "reason": reason,
        })

        row = result.mappings().first()
        return dict(row) if row else None


async def consume_approval(
    approval_id: str,
    user_id: str,
):
    async with engine.begin() as conn:
        result = await conn.execute(text("""
            UPDATE agent_approvals
            SET consumed_at = NOW()
            WHERE approval_id = :approval_id
              AND user_id = :user_id
              AND status = 'APPROVED'
              AND expires_at > NOW()
              AND consumed_at IS NULL
            RETURNING *
        """), {
            "approval_id": approval_id,
            "user_id": user_id,
        })

        row = result.mappings().first()
        return dict(row) if row else None
