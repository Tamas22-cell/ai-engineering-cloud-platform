"""Real quantum simulation API integration; no external provider or QPU."""
import asyncio
import json
import math
from pathlib import Path
import runpy
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

guard = runpy.run_path(str(Path(__file__).with_name("test-ci-dependency-recovery.py")))


async def exercise():
    from httpx import ASGITransport, AsyncClient
    from sqlalchemy import delete
    from core.config import settings
    from core.database import AsyncSessionLocal, engine
    from core.security import create_access_token
    from models.user import User
    from agents import ollama_quantum_agent as agent
    from main import app

    assert settings.database_url == guard["EXPECTED_DB"]
    assert settings.redis_url == guard["EXPECTED_REDIS"]
    assert not app.dependency_overrides
    uid = str(uuid4())
    checks = {}
    evidence = {}
    requests = []
    raw = uuid4().hex[:24]
    ip = "2001:db8:" + ":".join(raw[i:i+4] for i in range(0,24,4))
    mode = "success"

    class ProviderFixture:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, url, *, json):
            assert url.endswith("/api/chat")
            requests.append(json)
            if mode == "timeout":
                raise TimeoutError("synthetic private diagnostic")
            if mode == "invalid":
                message = {"content": ""}
            elif json["messages"][-1]["role"] == "tool":
                result = __import__("json").loads(json["messages"][-1]["content"])
                assert result["qubits"] == 2 and result["status"] == "success"
                message = {"content":"Verified Bell circuit fixture"}
            else:
                message = {"content":"","tool_calls":[{"id":"ci-bell","function":{"name":"quantum_bell","arguments":{}}}]}
            return SimpleNamespace(raise_for_status=lambda:None,json=lambda:{"message":message})

    async def expect(client, method, path, status, **kwargs):
        response = await asyncio.wait_for(client.request(method,"/quantum"+path,**kwargs),timeout=45)
        assert response.status_code == status, (method,path,response.status_code,status)
        return response.json()

    try:
        async with AsyncSessionLocal() as db:
            db.add(User(id=uid,email=f"ci-quantum-{uid}@example.invalid",hashed_password="not-a-login",role="viewer"))
            await db.commit()
        async with AsyncClient(transport=ASGITransport(app=app,client=(ip,12345)),base_url="http://ci-quantum") as client:
            bell = await expect(client,"GET","/bell",200)
            assert bell["qubits"] == 2 and bell["depth"] == 2 and bell["status"] == "success"
            for path in ("/simulate","/qaoa","/vqe","/portfolio","/qml","/teleportation","/noise"):
                await expect(client,"GET",path,401)
            await expect(client,"POST","/agent",401,json={"task":"Bell circuit"})
            client.headers["Authorization"] = "Bearer " + create_access_token(uid)
            await expect(client,"GET","/simulate?shots=0",422)
            await expect(client,"GET","/simulate?shots=8193",422)
            await expect(client,"GET","/noise?error_rate=0.31",422)
            checks["authentication_and_parameter_bounds"] = True

            sim = await expect(client,"GET","/simulate?shots=512",200)
            assert sim["backend"] == "AerSimulator" and sim["shots"] == 512
            assert set(sim["counts"]) <= {"00","11"} and sum(sim["counts"].values()) == 512
            assert sim["correlation_rate"] == 1 and math.isclose(sum(sim["probabilities"].values()),1)
            assert all(math.isclose(sim["probabilities"][k],v/512) for k,v in sim["counts"].items())
            checks["bell_aer_measurement"] = True

            qaoa = await expect(client,"GET","/qaoa",200)
            assert qaoa["execution_mode"] == "statevector_simulation"
            assert qaoa["qubits"] == 3 and qaoa["classical_baseline"]["cut_value"] == 2
            assert qaoa["cut_value"] == 2 and qaoa["sample_gap_to_classical"] == 0
            assert 0.99 <= qaoa["optimal_state_probability"] <= 1.000001
            assert 1.98 <= qaoa["expected_cut"] <= 2.000001
            vqe = await expect(client,"GET","/vqe",200)
            assert vqe["execution_mode"] == "statevector_simulation" and vqe["qubits"] == 2
            assert math.isclose(vqe["exact_energy"],-math.sqrt(2),abs_tol=1e-6)
            assert vqe["ground_state_energy"] >= vqe["exact_energy"]-1e-6
            assert vqe["absolute_error"] < 1e-4
            evidence["qaoa_expected_cut"] = qaoa["expected_cut"]
            evidence["vqe_absolute_error"] = vqe["absolute_error"]
            checks["qaoa_vqe_classical_reference"] = True

            portfolio = await expect(client,"GET","/portfolio",200)
            assert portfolio["data_source"] == "synthetic_demo"
            assert len(portfolio["selected_assets"]) == 2 and abs(portfolio["optimality_gap"]) < 1e-6
            assert 0 <= portfolio["selection_probability"] <= portfolio["feasible_probability"] <= 1.000001
            qml = await expect(client,"GET","/qml",200)
            assert qml["data_source"] == "synthetic_demo" and qml["test_samples"] == 4
            assert qml["test_accuracy"] >= 0.75 and qml["final_loss"] < qml["initial_loss"]
            assert len(qml["predictions"]) == 4 and set(qml["predictions"]) <= {-1,1}
            checks["synthetic_portfolio_and_qml"] = True

            tele = await expect(client,"GET","/teleportation",200)
            assert tele["success"] and tele["qubits"] == 3 and 0.999 <= tele["fidelity"] <= 1.000001
            ideal = await expect(client,"GET","/noise?error_rate=0",200)
            noisy = await expect(client,"GET","/noise?error_rate=0.2",200)
            assert ideal["correlation_rate"] == 1.0 and ideal["observed_error_rate"] == 0
            assert sum(noisy["counts"].values()) == 4096 and 0 < noisy["observed_error_rate"] < 0.5
            assert math.isclose(noisy["correlation_rate"]+noisy["observed_error_rate"],1)
            checks["teleportation_and_noise"] = True

            # Patch only the provider transport, not the graph or its ToolNode.
            with patch.object(agent,"QUANTUM_MODEL","qwen3:8b"), patch.object(agent,"httpx",SimpleNamespace(AsyncClient=lambda **kwargs:ProviderFixture())):
                await expect(client,"POST","/agent",422,json={"task":"  "})
                result = await expect(client,"POST","/agent",200,json={"task":"Create Bell circuit"})
                assert result["status"] == "success" and result["tools_used"] == ["quantum_bell"]
                assert result["answer"] == "Verified Bell circuit fixture" and len(requests) == 2
                assert any(t["function"]["name"] == "quantum_bell" for t in requests[0]["tools"])
                mode = "invalid"
                await expect(client,"POST","/agent",502,json={"task":"Invalid fixture"})
                mode = "timeout"
                failed = await expect(client,"POST","/agent",504,json={"task":"Timeout fixture"})
                assert "private diagnostic" not in str(failed)
            checks["quantum_agent_real_toolnode_and_failure_contract"] = True
    finally:
        try:
            async with AsyncSessionLocal() as db:
                await db.execute(delete(User).where(User.id==uid))
                await db.commit()
        finally:
            await engine.dispose()
    evidence.update({"status":"passed","scope":"disposable_ci_services","execution_mode":"local_simulation","agent_provider":"deterministic_stub","qpu_verified":False,"production_verified":False,"checks":checks})
    Path("quantum-integration-results.json").write_text(json.dumps(evidence,indent=2),encoding="utf-8")
    print(json.dumps(evidence,indent=2))


if __name__ == "__main__":
    guard["require_ci_services"]()
    asyncio.run(exercise())
