"""Provider-free LangGraph and human approval API integration in disposable CI."""
import asyncio
import json
from pathlib import Path
import runpy
from unittest.mock import patch
from uuid import uuid4

guard = runpy.run_path(str(Path(__file__).with_name("test-ci-dependency-recovery.py")))


async def exercise():
    from httpx import ASGITransport, AsyncClient
    from langchain_core.messages import AIMessage
    from sqlalchemy import delete, text, event
    from core.config import settings
    from core.database import AsyncSessionLocal, engine
    from core.security import create_access_token
    from models.user import User
    from models.audit_log import AuditLog
    from agents import planner_executor_reviewer as workflow
    from agents import multi_agent_orchestrator as multi
    from agents.postgres_memory import load_history, complete_workflow_run
    from main import app

    assert settings.database_url == guard["EXPECTED_DB"]
    assert settings.redis_url == guard["EXPECTED_REDIS"]
    assert not app.dependency_overrides
    ua, ub, viewer = [str(uuid4()) for _ in range(3)]
    users = [ua, ub, viewer]
    checks = {}
    plans, specialist_prompts = [], []
    supervisor_calls = 0
    concurrent_plans = {}
    both_planning = asyncio.Event()
    same_owner_plans = {}
    same_owner_ready = asyncio.Event()

    async def workflow_llm(prompt, **kwargs):
        if prompt.startswith("You are a senior AI engineering planner."):
            plans.append(prompt)
            task = prompt.rsplit("Current task:\n",1)[-1]
            if task in {"ci-concurrent-alpha","ci-concurrent-beta"}:
                concurrent_plans[task] = prompt
                if len(concurrent_plans)==2:
                    both_planning.set()
                await asyncio.wait_for(both_planning.wait(),timeout=8)
            if task in {"ci-same-owner-one","ci-same-owner-two"}:
                same_owner_plans[task] = prompt
                if len(same_owner_plans)==2:
                    same_owner_ready.set()
                await asyncio.wait_for(same_owner_ready.wait(),timeout=8)
            if "ci-provider-failure" in prompt:
                raise RuntimeError("private synthetic provider diagnostic")
            if "ci-provider-timeout" in prompt:
                raise TimeoutError("private synthetic timeout diagnostic")
            return "Synthetic plan"
        assert prompt.startswith("You are a senior AI engineering reviewer.")
        return "Synthetic reviewed answer"

    async def tool_executor(prompt):
        assert "Synthetic plan" in prompt
        return {"messages": [AIMessage(content="Synthetic execution")]}

    async def multi_llm(prompt, **kwargs):
        nonlocal supervisor_calls
        if prompt.startswith("Select specialist agents"):
            supervisor_calls += 1
            return '["research","coding","research","unknown"]'
        if prompt.startswith("Combine the specialist findings"):
            return "Synthetic multi-agent synthesis"
        specialist_prompts.append(prompt)
        return "Synthetic specialist finding"

    def headers(uid):
        return {"Authorization": "Bearer " + create_access_token(uid)}

    def client_for(uid):
        raw = uuid4().hex[:24]
        ip = "2001:db8:" + ":".join(raw[i:i+4] for i in range(0,24,4))
        return AsyncClient(transport=ASGITransport(app=app,client=(ip,12345)),base_url="http://ci-agent",headers=headers(uid))

    async def expect(client, method, path, status, **kwargs):
        result = await asyncio.wait_for(client.request(method,path,**kwargs),timeout=15)
        assert result.status_code == status, (method,path,result.status_code,status)
        return result.json()

    # Exercise deployed schema mode on the already migrated CI database.
    # Reject any attempted runtime DDL, even if IF NOT EXISTS would succeed.
    def forbid_runtime_ddl(conn,cursor,statement,parameters,context,executemany):
        if statement.lstrip().upper().startswith(("CREATE ","ALTER ","DROP ")):
            raise AssertionError("Runtime DDL forbidden in migrated schema mode")

    original_environment = settings.environment
    settings.environment = "staging"
    event.listen(engine.sync_engine,"before_cursor_execute",forbid_runtime_ddl)
    try:
        async with AsyncSessionLocal() as db:
            assert (await db.execute(text("SELECT version_num FROM alembic_version"))).scalar_one() == "f193ac7e042b"
            tables = ("agent_workflow_history","agent_workflow_runs","agent_approvals","prompt_versions")
            for table in tables:
                assert (await db.execute(text("SELECT to_regclass(:name) IS NOT NULL"),{"name":table})).scalar_one()
            for index in ("idx_prompt_active_version","ix_agent_workflow_runs_owner_created","ix_agent_approvals_owner_created"):
                assert (await db.execute(text("SELECT to_regclass(:name) IS NOT NULL"),{"name":index})).scalar_one()
            checks["agent_schema_migration_and_indexes"] = True
            db.add_all([User(id=uid,email=f"ci-agent-{uid}@example.invalid",hashed_password="not-a-login",role=role) for uid,role in [(ua,"developer"),(ub,"developer"),(viewer,"viewer")]])
            await db.commit()
        # Real graph, middleware, authentication, rate limiting and PostgreSQL.
        # Only the external model/tool-provider boundaries are replaced.
        with patch.object(workflow,"generate_response",workflow_llm), patch.object(workflow,"run_gpt_tool_agent",tool_executor), patch.object(multi,"generate_response",multi_llm):
            async with client_for(ua) as a, client_for(ub) as b, client_for(viewer) as v:
                chat = await expect(a,"POST","/agents/chat",200,json={"message":"ci-basic"})
                assert chat["response"] == "AI Agent received: ci-basic"
                thread = str(uuid4())
                first = await expect(a,"POST","/agents/workflow",200,json={"task":"ci-private-owner-alpha","thread_id":thread})
                assert first["thread_id"] == thread and first["response"] == "Synthetic reviewed answer"
                assert set(first["step_timings_ms"]) == {"planner","executor","reviewer"}
                assert all(t >= 0 for t in first["step_timings_ms"].values())
                await expect(a,"POST","/agents/workflow",200,json={"task":"ci-owner-followup","thread_id":thread})
                assert "ci-private-owner-alpha" in plans[-1]
                await expect(b,"POST","/agents/workflow",200,json={"task":"ci-other-owner","thread_id":thread})
                assert "ci-private-owner-alpha" not in plans[-1] and "ci-owner-followup" not in plans[-1]
                assert "ci-other-owner" not in str(await load_history(ua,thread))
                assert "ci-private-owner-alpha" not in str(await load_history(ub,thread))
                checks["workflow_graph_and_sequential_owner_memory"] = True

                failed = await expect(a,"POST","/agents/workflow",503,json={"task":"ci-provider-failure","thread_id":thread})
                timed = await expect(a,"POST","/agents/workflow",504,json={"task":"ci-provider-timeout","thread_id":thread})
                assert "private synthetic" not in str(failed) + str(timed)
                assert [h["content"] for h in await load_history(ua,thread) if h["role"]=="user"] == ["ci-private-owner-alpha","ci-owner-followup"]
                runs_a = await expect(a,"GET","/agents/workflow/runs",200)
                runs_b = await expect(b,"GET","/agents/workflow/runs",200)
                assert sorted(r["status"] for r in runs_a) == ["failed","success","success","timeout"]
                assert [r["task"] for r in runs_b] == ["ci-other-owner"]
                checks["workflow_failure_timeout_and_persisted_history"] = True

                # Existing owner-specific histories, same UUID, overlapping
                # graph invocations. Separate IPs avoid the prior rate window.
                assert workflow.planner_executor_reviewer.checkpointer is None
                async with client_for(ua) as ca, client_for(ub) as cb:
                    ra, rb = await asyncio.gather(
                        expect(ca,"POST","/agents/workflow",200,json={"task":"ci-concurrent-alpha","thread_id":thread}),
                        expect(cb,"POST","/agents/workflow",200,json={"task":"ci-concurrent-beta","thread_id":thread}),
                    )
                assert ra["thread_id"] == rb["thread_id"] == thread
                assert both_planning.is_set()
                assert "ci-private-owner-alpha" in concurrent_plans["ci-concurrent-alpha"]
                assert "ci-other-owner" not in concurrent_plans["ci-concurrent-alpha"]
                assert "ci-other-owner" in concurrent_plans["ci-concurrent-beta"]
                assert "ci-private-owner-alpha" not in concurrent_plans["ci-concurrent-beta"]
                assert [h["content"] for h in await load_history(ua,thread) if h["role"]=="user"] == ["ci-private-owner-alpha","ci-owner-followup","ci-concurrent-alpha"]
                assert [h["content"] for h in await load_history(ub,thread) if h["role"]=="user"] == ["ci-other-owner","ci-concurrent-beta"]
                checks["concurrent_same_uuid_cross_owner_isolation"] = True

                # Two overlapping invocations on a new thread by the SAME user.
                # Both planners start without history, both completed pairs persist.
                same_thread = str(uuid4())
                async with client_for(ua) as ca, client_for(ua) as cb:
                    await asyncio.gather(
                        expect(ca,"POST","/agents/workflow",200,json={"task":"ci-same-owner-one","thread_id":same_thread}),
                        expect(cb,"POST","/agents/workflow",200,json={"task":"ci-same-owner-two","thread_id":same_thread}),
                    )
                assert same_owner_ready.is_set()
                assert all("No previous conversation." in p for p in same_owner_plans.values())
                saved = await load_history(ua,same_thread)
                assert [h["role"] for h in saved] == ["user","assistant","user","assistant"]
                assert {h["content"] for h in saved if h["role"]=="user"} == {"ci-same-owner-one","ci-same-owner-two"}
                runs = await expect(a,"GET","/agents/workflow/runs",200)
                assert len([r for r in runs if r["thread_id"]==same_thread and r["status"]=="success"]) == 2

                # Existing row: concurrent appends respect the ten-message window.
                await asyncio.gather(*(complete_workflow_run(ua,same_thread,f"ci-tail-{i}","answer",1,{}) for i in range(4)))
                saved = await load_history(ua,same_thread)
                assert len(saved)==10 and [h["role"] for h in saved]==["user","assistant"]*5
                assert {f"ci-tail-{i}" for i in range(4)} <= {h["content"] for h in saved if h["role"]=="user"}
                assert await load_history(ub,same_thread)==[]
                # A DB constraint violation during success-record insertion must
                # roll back the preceding history update in the same transaction.
                before = saved
                try:
                    await complete_workflow_run(ua,same_thread,None,"not persisted",1,{})
                except Exception:
                    pass
                else:
                    raise AssertionError("Expected NOT NULL violation")
                assert await load_history(ua,same_thread)==before
                checks["atomic_same_owner_history_append_and_success_record"] = True

                # Register two versions for a specialist; activate version 2.
                name = "research_agent"
                template = {"name":name,"template":"CI research v1 {role} {task}"}
                await expect(v,"POST","/prompts/register",403,json=template)
                p1 = await expect(a,"POST","/prompts/register",200,json=template)
                p2 = await expect(a,"POST","/prompts/register",200,json={"name":name,"template":"CI research v2 {role} {task}"})
                assert p1["version"] == 1 and p2["version"] == 2 and p1["is_active"] and not p2["is_active"]
                await expect(a,"POST","/prompts/activate",200,json={"name":name,"version":2})
                await expect(b,"GET","/prompts/active",404,params={"name":name})
                active = await expect(a,"GET","/prompts/active",200,params={"name":name})
                assert active["checksum"] == p2["checksum"] and active["version"] == 2
                checks["prompt_versioning_and_owner_scope"] = True

                task = "ci approved technical analysis"
                await expect(a,"POST","/multi-agent/run",403,json={"task":task})
                await expect(v,"POST","/approvals/request",403,json={"task":task})
                approval = await expect(a,"POST","/approvals/request",200,json={"task":task})
                aid = approval["approval_id"]
                assert approval["status"] == "PENDING"
                await expect(a,"POST","/approvals/execute",403,json={"approval_id":aid})
                await expect(b,"POST","/approvals/decide",409,json={"approval_id":aid,"approved":True})
                await expect(b,"POST","/approvals/execute",403,json={"approval_id":aid})
                await expect(a,"POST","/approvals/decide",422,json={"approval_id":aid,"approved":"true"})
                approved = await expect(a,"POST","/approvals/decide",200,json={"approval_id":aid,"approved":True})
                assert approved["status"] == "APPROVED"
                assert supervisor_calls == 0
                async def consume():
                    return await asyncio.wait_for(a.post("/approvals/execute",json={"approval_id":aid}),timeout=15)
                results = await asyncio.gather(consume(),consume())
                assert sorted(r.status_code for r in results) == [200,403]
                executed = next(r.json() for r in results if r.status_code == 200)
                assert executed["approval_consumed"] and supervisor_calls == 1
                output = executed["workflow"]
                assert output["selected_agents"] == ["research","coding"]
                assert output["final_answer"] == "Synthetic multi-agent synthesis"
                assert output["results"]["research"]["prompt_version"] == 2
                assert output["results"]["research"]["prompt_checksum"] == p2["checksum"]
                assert any(p.startswith("CI research v2") for p in specialist_prompts)
                assert all(t["status"] == "success" for t in output["traces"])
                await expect(a,"POST","/approvals/execute",403,json={"approval_id":aid})
                records = await expect(a,"GET","/approvals/list",200)
                assert records[0]["approval_id"] == aid and records[0]["consumed_at"]
                assert await expect(b,"GET","/approvals/list",200) == []
                checks["approval_atomic_consumption_and_real_multi_agent_graph"] = True

                expired = await expect(b,"POST","/approvals/request",200,json={"task":"ci expired fixture"})
                expired_id = expired["approval_id"]
                await expect(b,"POST","/approvals/decide",200,json={"approval_id":expired_id,"approved":True})
                async with AsyncSessionLocal() as db:
                    await db.execute(text("UPDATE agent_approvals SET expires_at=NOW()-INTERVAL '1 second' WHERE approval_id=:id AND user_id=:uid"),{"id":expired_id,"uid":ub})
                    await db.commit()
                await expect(b,"POST","/approvals/execute",403,json={"approval_id":expired_id})
                assert (await expect(b,"GET","/approvals/list",200))[0]["status"] == "EXPIRED"
                assert supervisor_calls == 1
                checks["expired_approval_denied"] = True
                async with AsyncSessionLocal() as db:
                    events = (await db.execute(text("SELECT event_type FROM audit_logs WHERE user_id=:uid"),{"uid":ua})).scalars().all()
                assert {"approval_requested","approval_approved","approval_execution_completed","approval_execution_denied","prompt_version_created","prompt_version_activated"} <= set(events)
                checks["persisted_agent_audit_events"] = True
        checks["agent_stores_operate_without_runtime_ddl"] = True
    finally:
        event.remove(engine.sync_engine,"before_cursor_execute",forbid_runtime_ddl)
        settings.environment = original_environment
        try:
            async with AsyncSessionLocal() as db:
                for table in ("agent_workflow_history","agent_workflow_runs","agent_approvals","prompt_versions"):
                    if (await db.execute(text("SELECT to_regclass(:name)"),{"name":table})).scalar_one() is not None:
                        await db.execute(text("DELETE FROM "+table+" WHERE user_id IN (:a,:b,:v)"),{"a":ua,"b":ub,"v":viewer})
                await db.execute(delete(AuditLog).where(AuditLog.user_id.in_(users)))
                await db.execute(delete(User).where(User.id.in_(users)))
                await db.commit()
        finally:
            await engine.dispose()
    evidence = {"status":"passed","scope":"disposable_ci_services","provider":"deterministic_stubs","production_verified":False,"checks":checks}
    Path("agent-integration-results.json").write_text(json.dumps(evidence,indent=2),encoding="utf-8")
    print(json.dumps(evidence,indent=2))


if __name__ == "__main__":
    guard["require_ci_services"]()
    asyncio.run(exercise())
