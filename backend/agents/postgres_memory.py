"""Persistent, user-scoped workflow history stored in PostgreSQL.

Schema is managed by Alembic; legacy local development may bootstrap tables.
"""
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from core.database import engine
from agents.schema_mode import allow_runtime_agent_ddl

_CREATE = """
CREATE TABLE IF NOT EXISTS agent_workflow_history (
    user_id VARCHAR(36) NOT NULL,
    thread_id VARCHAR(36) NOT NULL,
    history JSONB NOT NULL DEFAULT '[]'::jsonb,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (user_id, thread_id)
)
"""


async def load_history(user_id: str, thread_id: str) -> list[dict[str, str]]:
    async with engine.begin() as connection:
        if allow_runtime_agent_ddl():
            await connection.execute(text(_CREATE))
        result = await connection.execute(
            text("SELECT history FROM agent_workflow_history WHERE user_id=:user_id AND thread_id=:thread_id"),
            {"user_id": user_id, "thread_id": thread_id},
        )
        row = result.first()
        return row[0][-10:] if row else []


async def save_history(user_id: str, thread_id: str, history: list[dict[str, str]]) -> None:
    import json
    async with engine.begin() as connection:
        if allow_runtime_agent_ddl():
            await connection.execute(text(_CREATE))
        await connection.execute(text("""
            INSERT INTO agent_workflow_history (user_id, thread_id, history, updated_at)
            VALUES (:user_id, :thread_id, CAST(:history AS jsonb), NOW())
            ON CONFLICT (user_id, thread_id) DO UPDATE SET
                history=EXCLUDED.history, updated_at=NOW()
        """), {"user_id": user_id, "thread_id": thread_id,
               "history": json.dumps(history[-10:], ensure_ascii=False)})


_RUNS_CREATE = """
CREATE TABLE IF NOT EXISTS agent_workflow_runs (
    id UUID PRIMARY KEY,
    user_id VARCHAR(36) NOT NULL,
    thread_id UUID NOT NULL,
    task TEXT NOT NULL,
    status VARCHAR(16) NOT NULL,
    duration_ms DOUBLE PRECISION NOT NULL,
    step_timings JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
)
"""


async def record_workflow_run(user_id: str, thread_id: str, task: str,
                              status: str, duration_ms: float,
                              step_timings: dict[str, float]) -> None:
    import json
    from uuid import uuid4
    async with engine.begin() as connection:
        if allow_runtime_agent_ddl():
            await connection.execute(text(_RUNS_CREATE))
        await connection.execute(text("""
            INSERT INTO agent_workflow_runs
            (id, user_id, thread_id, task, status, duration_ms, step_timings)
            VALUES (:id, :user_id, :thread_id, :task, :status,
                    :duration_ms, CAST(:step_timings AS jsonb))
        """), {"id": str(uuid4()), "user_id": user_id, "thread_id": thread_id,
               "task": task, "status": status, "duration_ms": duration_ms,
               "step_timings": json.dumps(step_timings)})


async def complete_workflow_run(user_id: str, thread_id: str, task: str,
                                answer: str, duration_ms: float,
                                step_timings: dict[str, float]) -> None:
    """Append one completed turn and record success in a single transaction.

    Lock the owner/thread row only while persisting, never during inference.
    Concurrent answers can use the same prior snapshot, but neither completed
    turn replaces the other. The latest five turns are retained.
    """
    import json
    from uuid import uuid4

    if not isinstance(answer, str) or not answer.strip():
        raise ValueError("Completed workflow answer cannot be empty")
    params = {"user_id": user_id, "thread_id": thread_id}
    async with engine.begin() as connection:
        if allow_runtime_agent_ddl():
            await connection.execute(text(_CREATE))
        if allow_runtime_agent_ddl():
            await connection.execute(text(_RUNS_CREATE))
        # Also serialize first-time writers to an initially absent row.
        await connection.execute(text("""
            INSERT INTO agent_workflow_history (user_id, thread_id)
            VALUES (:user_id, :thread_id)
            ON CONFLICT (user_id, thread_id) DO NOTHING
        """), params)
        row = await connection.execute(text("""
            SELECT history FROM agent_workflow_history
            WHERE user_id=:user_id AND thread_id=:thread_id
            FOR UPDATE
        """), params)
        history = row.scalar_one()
        updated = (history + [
            {"role": "user", "content": task},
            {"role": "assistant", "content": answer},
        ])[-10:]
        await connection.execute(text("""
            UPDATE agent_workflow_history
            SET history=CAST(:history AS jsonb), updated_at=NOW()
            WHERE user_id=:user_id AND thread_id=:thread_id
        """), {**params, "history": json.dumps(updated, ensure_ascii=False)})
        await connection.execute(text("""
            INSERT INTO agent_workflow_runs
            (id, user_id, thread_id, task, status, duration_ms, step_timings)
            VALUES (:id, :user_id, :thread_id, :task, 'success',
                    :duration_ms, CAST(:step_timings AS jsonb))
        """), {**params, "id": str(uuid4()), "task": task,
               "duration_ms": duration_ms, "step_timings": json.dumps(step_timings)})


async def list_workflow_runs(user_id: str, limit: int = 20) -> list[dict]:
    async with engine.begin() as connection:
        if allow_runtime_agent_ddl():
            await connection.execute(text(_RUNS_CREATE))
        result = await connection.execute(text("""
            SELECT id, thread_id, task, status, duration_ms, step_timings, created_at
            FROM agent_workflow_runs WHERE user_id = :user_id
            ORDER BY created_at DESC, id DESC LIMIT :limit
        """), {"user_id": user_id, "limit": min(max(limit, 1), 50)})
        return [dict(row) for row in result.mappings().all()]
