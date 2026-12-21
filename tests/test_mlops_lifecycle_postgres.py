"""Two-session concurrency check against the disposable GitHub Actions DB only."""
import asyncio
import os
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from api.experiments import record_metric, MetricCreate
from models.user import User
from models.model_registry import RegisteredModel
from models.ml_experiment import MLExperiment, MLExperimentRun, MLExperimentMetric


@pytest.mark.asyncio
async def test_terminal_transition_blocks_concurrent_metric_and_refreshes_stale_read():
    url = os.getenv("DATABASE_URL", "")
    if os.getenv("GITHUB_ACTIONS") != "true" or url != "postgresql+asyncpg://postgres:postgres@localhost:5432/aiplatform":
        pytest.skip("Only runs against disposable GitHub Actions PostgreSQL")
    engine = create_async_engine(url)
    uid, mid, eid, rid = [str(uuid4()) for _ in range(4)]
    try:
        async with AsyncSession(engine) as db:
            db.add(User(id=uid,email=f"lock-{uid}@example.invalid",hashed_password="not-a-login",role="developer"))
            await db.flush()
            db.add(RegisteredModel(id=mid,name=f"lock-{mid}",version="v1",framework="test",created_by=uid))
            await db.flush()
            db.add(MLExperiment(id=eid,name="lock-test",model_id=mid,created_by=uid))
            await db.flush()
            db.add(MLExperimentRun(id=rid,experiment_id=eid,status="running",created_by=uid))
            await db.commit()
        async with AsyncSession(engine,expire_on_commit=False) as writer, AsyncSession(engine,expire_on_commit=False) as reader:
            stale = await reader.get(MLExperimentRun,rid)
            assert stale.status=="running"
            locked = await writer.get(MLExperimentRun,rid,with_for_update=True)
            locked.status="completed"
            await writer.flush()
            task = asyncio.create_task(record_metric(rid,MetricCreate(name="mae",value=0.1),user=SimpleNamespace(id=uid),db=reader))
            try:
                await asyncio.sleep(0.15)
                assert not task.done(), "Metric must wait for terminal transition lock"
                await writer.commit()
                with pytest.raises(HTTPException) as exc:
                    await asyncio.wait_for(task,timeout=5)
                assert exc.value.status_code==409
            finally:
                if not task.done():
                    task.cancel()
                    await asyncio.gather(task,return_exceptions=True)
                await writer.rollback()
                await reader.rollback()
        async with AsyncSession(engine) as db:
            assert (await db.execute(select(MLExperimentMetric).where(MLExperimentMetric.run_id==rid))).scalars().all()==[]
    finally:
        try:
            async with AsyncSession(engine) as db:
                await db.execute(delete(MLExperimentRun).where(MLExperimentRun.id==rid))
                await db.execute(delete(MLExperiment).where(MLExperiment.id==eid))
                await db.execute(delete(RegisteredModel).where(RegisteredModel.id==mid))
                await db.execute(delete(User).where(User.id==uid))
                await db.commit()
        finally:
            await engine.dispose()
