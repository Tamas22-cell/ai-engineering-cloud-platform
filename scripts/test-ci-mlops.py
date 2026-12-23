"""Provider-free model lifecycle integration on disposable CI services."""
import asyncio
import hashlib
import json
import math
import os
from pathlib import Path
import runpy
from uuid import uuid4

guard = runpy.run_path(str(Path(__file__).with_name("test-ci-dependency-recovery.py")))


async def exercise():
    from httpx import ASGITransport, AsyncClient
    from sqlalchemy import delete, select, text
    from core.config import settings
    from core.database import AsyncSessionLocal, engine
    from core.security import create_access_token
    from models.user import User
    from models.model_registry import RegisteredModel
    from models.ml_experiment import MLExperiment, MLExperimentRun
    from models.active_model_version import ActiveModelVersion
    from models.audit_log import AuditLog
    from main import app

    assert settings.database_url == guard["EXPECTED_DB"]
    assert settings.redis_url == guard["EXPECTED_REDIS"]
    assert not app.dependency_overrides
    revision = os.environ["GITHUB_SHA"]
    assert len(revision) == 40
    os.environ["RENDER_GIT_COMMIT"] = revision
    admin, developer, viewer = [str(uuid4()) for _ in range(3)]
    users = [admin, developer, viewer]
    checks = {}
    prefix = "/mlops/training"
    registry = "/mlops/models"
    experiments = "/mlops/experiments"
    async def expect(client, method, path, status, role=developer, **kwargs):
        response = await asyncio.wait_for(client.request(method,path,headers={"Authorization":"Bearer "+create_access_token(role)},**kwargs),timeout=15)
        assert response.status_code == status, (method,path,response.status_code,status)
        return response.json()

    try:
        async with AsyncSessionLocal() as db:
            db.add_all([User(id=uid,email=f"ci-mlops-{uid}@example.invalid",hashed_password="not-a-login",role=role) for uid,role in [(admin,"admin"),(developer,"developer"),(viewer,"viewer")]])
            await db.commit()
        async with AsyncClient(transport=ASGITransport(app=app),base_url="http://ci-mlops") as client:
            definition = {"name":"ci-model-"+uuid4().hex,"version":"v1","framework":"numpy"}
            await expect(client,"POST",registry,403,viewer,json=definition)
            model = await expect(client,"POST",registry,201,json=definition)
            mid = model["id"]
            assert model["stage"] == "development"
            await expect(client,"POST",registry,409,json=definition)
            experiment = await expect(client,"POST",experiments,201,json={"name":"CI lifecycle","model_id":mid})
            eid = experiment["id"]
            ep = f"{prefix}/experiments/{eid}"
            await expect(client,"POST",ep+"/predict-active",409,json={"values":[1]})
            await expect(client,"POST",ep+"/run",403,viewer,json={})
            checks["registry_and_role_gates"] = True

            x = [float(i)/10 for i in range(-50,50)]
            a = {"x_values":x,"y_values":[2*v+1 for v in x],"epochs":300,"seed":42}
            b = {**a,"y_values":[3*v-2 for v in x]}
            first = await expect(client,"POST",ep+"/run",201,json=a)
            second = await expect(client,"POST",ep+"/run",201,json=b)
            ra, rb = first["run_id"], second["run_id"]
            for result in (first,second):
                assert result["status"] == "completed"
                assert result["train_samples"] == 80 and result["test_samples"] == 20
                assert result["metrics"]["mae"] < 1e-5 and result["metrics"]["r2"] > 0.99999
            before = await expect(client,"GET",f"{experiments}/{eid}/runs",200)
            await expect(client,"POST",ep+"/run",422,json={**a,"x_values":[1.0]*100})
            after = await expect(client,"GET",f"{experiments}/{eid}/runs",200)
            assert {r["id"] for r in before} == {r["id"] for r in after} == {ra,rb}
            await expect(client,"POST",f"{experiments}/{eid}/runs",422,json={"hyperparameters":{"model_artifact":{}}})
            await expect(client,"POST",f"{experiments}/runs/{ra}/metrics",409,json={"name":"mae","value":0})
            checks["training_metrics_and_invalid_training_rollback"] = True

            artifacts = []
            for rid in (ra,rb):
                record = await expect(client,"GET",f"{prefix}/runs/{rid}/artifact",200)
                canonical = json.dumps(record["artifact"],sort_keys=True,separators=(",",":"),allow_nan=False)
                assert hashlib.sha256(canonical.encode()).hexdigest() == record["sha256"]
                assert record["git_commit_sha"] == revision
                assert record["dataset_version"].startswith("linear-v2-")
                artifacts.append(record)
            assert artifacts[0]["dataset_version"] != artifacts[1]["dataset_version"]
            assert artifacts[0]["sha256"] != artifacts[1]["sha256"]
            checks["artifact_integrity_and_dataset_provenance"] = True

            preview = await expect(client,"GET",ep+f"/rollback-preview/{ra}",200)
            assert preview["eligible_for_activation_review"] and not preview["active_version_changed"]
            await expect(client,"POST",ep+f"/active-version/{ra}",403)
            active = await expect(client,"POST",ep+f"/active-version/{ra}",200,admin)
            assert active["previous_run_id"] is None and active["active_run_id"] == ra and not active["artifact_deployed"]
            values = [-1.0,0.0,2.0]
            prediction = await expect(client,"POST",ep+"/predict-active",200,json={"values":values})
            assert prediction["active_run_id"] == ra
            assert all(math.isclose(p,2*v+1,abs_tol=1e-5) for p,v in zip(prediction["predictions"],values))
            switched = await expect(client,"POST",ep+f"/active-version/{rb}",200,admin)
            assert switched["previous_run_id"] == ra and switched["active_run_id"] == rb
            prediction = await expect(client,"POST",ep+"/predict-active",200,json={"values":values})
            assert prediction["active_run_id"] == rb
            assert all(math.isclose(p,3*v-2,abs_tol=1e-5) for p,v in zip(prediction["predictions"],values))
            rolled = await expect(client,"POST",ep+f"/active-version/{ra}",200,admin)
            assert rolled["previous_run_id"] == rb and rolled["active_run_id"] == ra
            catalog = await expect(client,"GET",ep+"/artifact-versions",200)
            assert catalog["active_version_id"] == ra and catalog["active_version_valid"] and catalog["rollback_supported"]
            assert sum(v["active"] for v in catalog["versions"]) == 1
            checks["version_activation_inference_and_rollback"] = True

            await expect(client,"POST",ep+"/predict-active",200,json={"values":[100.0]*32})
            drift = await expect(client,"GET",f"{prefix}/runs/{ra}/input-drift",200)
            assert drift["sample_count"] == 35 and drift["batch_count"] == 2
            assert drift["status"] == "drift_detected" and "mean_shift" in drift["signals"]
            assert "high_outlier_rate" in drift["signals"]
            checks["persisted_input_drift_aggregates"] = True

            # Force an actual PostgreSQL write failure for this synthetic run
            # only. The API must survive rollback/expired ORM instances and
            # explicitly report that drift data was not recorded.
            from sqlalchemy import event
            def reject_fixture_drift(conn,cursor,statement,parameters,context,executemany):
                if "INSERT INTO mlops_input_drift_batches" in statement and ra in parameters:
                    return "SELECT 1/0", ()
                return statement, parameters
            event.listen(engine.sync_engine,"before_cursor_execute",reject_fixture_drift,retval=True)
            try:
                for path in (f"{prefix}/runs/{ra}/predict",ep+"/predict-active"):
                    degraded = await expect(client,"POST",path,200,json={"values":values})
                    assert degraded["run_id"] == ra and degraded["drift_recorded"] is False
                    assert all(math.isclose(p,2*v+1,abs_tol=1e-5) for p,v in zip(degraded["predictions"],values))
                    if path.endswith("predict-active"):
                        assert degraded["active_run_id"] == ra
            finally:
                event.remove(engine.sync_engine,"before_cursor_execute",reject_fixture_drift)
            unchanged = await expect(client,"GET",f"{prefix}/runs/{ra}/input-drift",200)
            assert unchanged["sample_count"] == 35 and unchanged["batch_count"] == 2
            checks["inference_survives_real_drift_write_rollback"] = True

            ready = await expect(client,"GET",f"{experiments}/runs/{ra}/staging-readiness",200)
            assert ready["ready_for_staging_review"] and not ready["deployed"]
            await expect(client,"PATCH",registry+f"/{mid}/stage",409,admin,json={"stage":"staging"})
            await expect(client,"POST",f"{experiments}/runs/{ra}/promote-to-staging",403)
            promoted = await expect(client,"POST",f"{experiments}/runs/{ra}/promote-to-staging",200,admin)
            assert promoted["model_stage"] == "staging" and promoted["audit_logged"] and not promoted["artifact_deployed"]
            await expect(client,"PATCH",registry+f"/{mid}/stage",409,admin,json={"stage":"production"})
            checks["staging_review_and_production_block"] = True

            async with AsyncSessionLocal() as db:
                row = await db.get(MLExperimentRun,rb)
                row.hyperparameters = {**row.hyperparameters,"artifact_sha256":"0"*64}
                await db.commit()
            await expect(client,"GET",f"{prefix}/runs/{rb}/artifact",409)
            await expect(client,"POST",f"{prefix}/runs/{rb}/predict",409,json={"values":[1]})
            await expect(client,"POST",ep+f"/active-version/{rb}",409,admin)
            assert (await expect(client,"GET",ep+"/active-version",200))["active_run_id"] == ra
            async with AsyncSessionLocal() as db:
                pointer = await db.get(ActiveModelVersion,eid)
                assert pointer.run_id == ra
                events = (await db.execute(select(AuditLog.event_type).where(AuditLog.user_id == admin))).scalars().all()
                assert events.count("mlops_active_version_changed") == 3
                assert any(v.startswith("mlops.staging.promoted:") for v in events)
            checks["corrupted_artifact_rejected_and_audit_persisted"] = True

            # Bounded closed-loop inference load on the real authenticated ASGI
            # endpoint, active model, PostgreSQL and drift writes. No LLM calls.
            import time
            load = []
            drift_path = f"{prefix}/runs/{ra}/input-drift"
            baseline = await expect(client, "GET", drift_path, 200)
            for concurrency in (1, 4, 8):
                requests = 100
                latencies = []
                errors = []
                pending = iter(range(requests))
                active = 0
                peak_active = 0

                async def worker():
                    nonlocal active, peak_active
                    for _ in pending:
                        started = time.perf_counter()
                        active += 1
                        peak_active = max(peak_active, active)
                        try:
                            result = await expect(client, "POST", ep + "/predict-active", 200,
                                                  json={"values": values})
                            assert result["active_run_id"] == ra and result["count"] == len(values)
                            assert result["drift_recorded"] is True
                            assert len(result["predictions"]) == len(values)
                            assert all(math.isclose(p, 2*v+1, abs_tol=1e-5)
                                       for p, v in zip(result["predictions"], values))
                            latencies.append((time.perf_counter() - started) * 1000)
                        except Exception as exc:
                            errors.append(type(exc).__name__)
                        finally:
                            active -= 1

                stage_started = time.perf_counter()
                await asyncio.wait_for(asyncio.gather(*(worker() for _ in range(concurrency))), timeout=60)
                elapsed = time.perf_counter() - stage_started
                ordered = sorted(latencies)
                def percentile(q):
                    return round(ordered[math.ceil(q * len(ordered)) - 1], 3) if ordered else None
                stage = {"concurrency": concurrency, "peak_in_flight": peak_active,
                         "requests": requests, "successful": len(ordered), "failed": len(errors),
                         "error_rate": len(errors) / requests, "elapsed_seconds": round(elapsed, 3),
                         "successful_requests_per_second": round(len(ordered) / elapsed, 3),
                         "p50_ms": percentile(.50), "p95_ms": percentile(.95), "p99_ms": percentile(.99)}
                load.append(stage)
                print("INFERENCE LOAD:", json.dumps(stage))
                Path("mlops-integration-results.json").write_text(json.dumps({
                    "status": "in_progress", "scope": "disposable_ci_services",
                    "production_verified": False, "inference_load": load}, indent=2), encoding="utf-8")
                assert len(ordered) == requests and not errors and peak_active == concurrency
            observed = await expect(client, "GET", drift_path, 200)
            assert observed["batch_count"] - baseline["batch_count"] == 300
            assert observed["sample_count"] - baseline["sample_count"] == 300 * len(values)
            checks["bounded_real_inference_load_and_drift_persistence"] = True
    finally:
        try:
            async with AsyncSessionLocal() as db:
                model_ids = select(RegisteredModel.id).where(RegisteredModel.created_by.in_(users))
                exp_ids = select(MLExperiment.id).where(MLExperiment.model_id.in_(model_ids))
                await db.execute(delete(ActiveModelVersion).where(ActiveModelVersion.experiment_id.in_(exp_ids)))
                await db.execute(delete(MLExperiment).where(MLExperiment.model_id.in_(model_ids)))
                await db.execute(delete(RegisteredModel).where(RegisteredModel.created_by.in_(users)))
                await db.execute(delete(AuditLog).where(AuditLog.user_id.in_(users)))
                await db.execute(delete(User).where(User.id.in_(users)))
                await db.commit()
        finally:
            await engine.dispose()
    evidence = {"status":"passed","scope":"disposable_ci_services","data":"synthetic_regression","production_verified":False,"checks":checks,"inference_load":load}
    Path("mlops-integration-results.json").write_text(json.dumps(evidence,indent=2),encoding="utf-8")
    print(json.dumps(evidence,indent=2))


if __name__ == "__main__":
    guard["require_ci_services"]()
    asyncio.run(exercise())
