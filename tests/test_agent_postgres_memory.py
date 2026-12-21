"""Regression tests for persistent, user-scoped Agent Memory."""
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from agents import postgres_memory


@pytest.mark.asyncio
async def test_workflow_memory_is_user_scoped(monkeypatch):
    # Test the SQL parameterization without needing a live database.
    statements = []
    class Result:
        def first(self):
            return ([{"role": "user", "content": "saved"}],)
    class Connection:
        async def execute(self, statement, params=None):
            statements.append((str(statement), params))
            return Result()
    class Context:
        async def __aenter__(self):
            return Connection()
        async def __aexit__(self, *args):
            return False
    class Engine:
        def begin(self):
            return Context()
    monkeypatch.setattr(postgres_memory, "engine", Engine())
    thread = str(uuid4())
    history = await postgres_memory.load_history("user-a", thread)
    assert history[0]["content"] == "saved"
    assert statements[-1][1] == {"user_id": "user-a", "thread_id": thread}
    await postgres_memory.save_history("user-a", thread, history)
    assert statements[-1][1]["user_id"] == "user-a"
    assert statements[-1][1]["thread_id"] == thread
    assert "saved" in statements[-1][1]["history"]


@pytest.mark.asyncio
async def test_deployed_stores_do_not_issue_schema_ddl(monkeypatch):
    from agents import approval_store, prompt_store, schema_mode
    from core.config import settings
    monkeypatch.setattr(settings, "environment", "production")
    assert not schema_mode.allow_runtime_agent_ddl()
    for store in (approval_store,prompt_store):
        class Engine:
            def begin(self):
                raise AssertionError("Unexpected runtime DDL connection")
        monkeypatch.setattr(store,"engine",Engine())
        await store.initialize_store()


def test_local_runtime_bootstrap_compatibility(monkeypatch):
    from agents.schema_mode import allow_runtime_agent_ddl
    from core.config import settings
    for mode,expected in [("local",True),("development",True),("production",False),("staging",False)]:
        monkeypatch.setattr(settings,"environment",mode)
        assert allow_runtime_agent_ddl() is expected
