"""Exercise admission under deterministic concurrency, without live traffic."""
import asyncio
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from core.config import Settings
from core.request_admission import RequestAdmissionMiddleware
from main import app


def scope(path="/agents/workflow", method="POST", root_path=""):
    return {"type":"http","path":path,"method":method,"root_path":root_path,"headers":[]}


async def request(guard, path="/agents/workflow", method="POST", root_path=""):
    sent = []
    receive = AsyncMock(side_effect=AssertionError("Admission must not read the body"))
    async def send(message):
        sent.append(message)
    await guard(scope(path,method,root_path),receive,send)
    receive.assert_not_awaited()
    return sent


class HeldEndpoint:
    def __init__(self):
        self.entered = asyncio.Queue()
        self.release = asyncio.Event()

    async def __call__(self, scope, receive, send):
        await self.entered.put(scope["path"])
        await self.release.wait()
        await send({"type":"http.response.start","status":200,"headers":[]})
        await send({"type":"http.response.body","body":b"ok"})


@pytest.mark.asyncio
async def test_general_capacity_and_reserved_probes():
    target = HeldEndpoint()
    guard = RequestAdmissionMiddleware(target,max_requests=1,max_uploads=1,max_probes=1)
    first = asyncio.create_task(request(guard))
    try:
        assert await asyncio.wait_for(target.entered.get(),2)=="/agents/workflow"
        rejected = await request(guard)
        assert rejected[0]["status"]==503
        assert (b"retry-after",b"1") in rejected[0]["headers"]
        # Integration and external delivery probes cannot consume reserved slots.
        assert (await request(guard,"/health/integrations","GET"))[0]["status"]==503
        assert (await request(guard,"/health/live","POST"))[0]["status"]==503
        live = asyncio.create_task(request(guard,"/backend/health/live","GET","/backend"))
        try:
            assert await asyncio.wait_for(target.entered.get(),2)=="/backend/health/live"
            assert (await request(guard,"/metrics","GET"))[0]["status"]==503
        finally:
            target.release.set()
            assert (await live)[0]["status"]==200
    finally:
        target.release.set()
        assert (await first)[0]["status"]==200
    assert (await request(guard))[0]["status"]==200


@pytest.mark.asyncio
async def test_upload_sub_limit_preserves_general_capacity():
    target = HeldEndpoint()
    guard = RequestAdmissionMiddleware(target,max_requests=2,max_uploads=1,max_probes=1)
    upload = asyncio.create_task(request(guard,"/rag/upload"))
    general = None
    try:
        assert await asyncio.wait_for(target.entered.get(),2)=="/rag/upload"
        assert (await request(guard,"/rag/upload/"))[0]["status"]==503
        general = asyncio.create_task(request(guard))
        assert await asyncio.wait_for(target.entered.get(),2)=="/agents/workflow"
        assert (await request(guard))[0]["status"]==503
    finally:
        target.release.set()
        assert (await upload)[0]["status"]==200
        if general is not None:
            assert (await general)[0]["status"]==200
    assert (await request(guard,"/rag/upload"))[0]["status"]==200


@pytest.mark.asyncio
async def test_release_on_cancellation_and_exception():
    target = HeldEndpoint()
    guard = RequestAdmissionMiddleware(target,max_requests=1,max_uploads=1,max_probes=1)
    running = asyncio.create_task(request(guard,"/rag/upload"))
    await asyncio.wait_for(target.entered.get(),2)
    running.cancel()
    with pytest.raises(asyncio.CancelledError):
        await running
    assert guard._active_requests==guard._active_uploads==0
    original = guard.app
    guard.app = AsyncMock(side_effect=RuntimeError("fixture"))
    with pytest.raises(RuntimeError):
        await request(guard,"/rag/upload")
    assert guard._active_requests==guard._active_uploads==0
    guard.app = original
    target.release.set()
    assert (await request(guard,"/rag/upload"))[0]["status"]==200


@pytest.mark.asyncio
async def test_probe_release_after_failure():
    guard = RequestAdmissionMiddleware(AsyncMock(side_effect=RuntimeError("fixture")),max_probes=1)
    with pytest.raises(RuntimeError):
        await request(guard,"/health/ready","GET")
    assert guard._active_probes==0


@pytest.mark.parametrize("key,value",[
    ("max_concurrent_requests",0),("max_concurrent_requests",129),
    ("max_concurrent_uploads",0),("max_concurrent_probes",17),
])
def test_config_rejects_invalid_limits(key,value):
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        Settings(**{key:value})


def test_main_admission_rejection_preserves_security_headers(monkeypatch):
    monkeypatch.setattr(RequestAdmissionMiddleware,"_try_admit",lambda self,probe,upload:False)
    response=TestClient(app).get("/",headers={"Origin":"http://localhost:3000"})
    assert response.status_code==503
    assert response.headers["retry-after"]=="1"
    assert response.headers["cache-control"]=="no-store"
    assert response.headers["x-request-id"]
    assert response.headers["access-control-allow-origin"]=="http://localhost:3000"


@pytest.mark.asyncio
async def test_reserved_probe_cancellation_releases_capacity():
    target = HeldEndpoint()
    guard = RequestAdmissionMiddleware(target, max_probes=1)
    running = asyncio.create_task(request(guard, "/health/live", "GET"))
    try:
        assert await asyncio.wait_for(target.entered.get(), 2) == "/health/live"
        assert (await request(guard, "/health/ready", "GET"))[0]["status"] == 503
    finally:
        running.cancel()
        with pytest.raises(asyncio.CancelledError):
            await running
    assert guard._active_probes == 0
    target.release.set()
    assert (await request(guard, "/health/ready", "GET"))[0]["status"] == 200


@pytest.mark.asyncio
async def test_health_probe_prefix_does_not_bypass_general_capacity():
    target = HeldEndpoint()
    guard = RequestAdmissionMiddleware(target, max_requests=1, max_uploads=1, max_probes=1)
    running = asyncio.create_task(request(guard))
    try:
        await asyncio.wait_for(target.entered.get(), 2)
        assert (await request(guard, "/health/live-extra", "GET"))[0]["status"] == 503
        assert (await request(guard, "/backend-other/health/live", "GET", "/backend"))[0]["status"] == 503
    finally:
        target.release.set()
        assert (await running)[0]["status"] == 200
