import json
from sqlalchemy import text
from core.database import engine
from agents.model_drift import ModelMetrics, ModelDriftDetector


CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS model_drift_history (
    id BIGSERIAL PRIMARY KEY,
    user_id TEXT NOT NULL,
    model_name TEXT NOT NULL,
    status TEXT NOT NULL,
    drift_score DOUBLE PRECISION NOT NULL,
    report JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
)
"""


async def initialize_store():
    async with engine.begin() as conn:
        await conn.execute(text(CREATE_TABLE))
        await conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_model_drift_history
            ON model_drift_history
            (user_id, model_name, created_at DESC)
        """))


async def save_drift_report(
    user_id: str,
    model_name: str,
    baseline: ModelMetrics,
    current: ModelMetrics,
):
    detector = ModelDriftDetector()
    report = detector.detect(baseline, current)

    await initialize_store()

    async with engine.begin() as conn:
        result = await conn.execute(
            text("""
                INSERT INTO model_drift_history
                (user_id, model_name, status, drift_score, report)
                VALUES (
                    :user_id,
                    :model_name,
                    :status,
                    :drift_score,
                    CAST(:report AS JSONB)
                )
                RETURNING id
            """),
            {
                "user_id": user_id,
                "model_name": model_name,
                "status": report["status"],
                "drift_score": report["drift_score"],
                "report": json.dumps(report, allow_nan=False),
            },
        )

        report["id"] = result.scalar_one()

    return report


async def get_drift_history(
    user_id: str,
    model_name: str,
    limit: int = 50,
):
    await initialize_store()

    limit = max(1, min(limit, 200))

    async with engine.begin() as conn:
        result = await conn.execute(
            text("""
                SELECT id, model_name, status,
                       drift_score, report, created_at
                FROM model_drift_history
                WHERE user_id = :user_id
                  AND model_name = :model_name
                ORDER BY created_at DESC, id DESC
                LIMIT :limit
            """),
            {
                "user_id": user_id,
                "model_name": model_name,
                "limit": limit,
            },
        )

        return [
            dict(row)
            for row in result.mappings().all()
        ]
