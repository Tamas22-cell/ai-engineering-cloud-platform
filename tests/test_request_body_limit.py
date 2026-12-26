"""HTTP body limits tested without external services or oversized network requests."""
import asyncio
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient
from core import request_body_limit as limits
from main import app


async def exercise(chunks, *, path="/auth/refresh", headers=(), method="POST", root_path=""):
    sent, received = [], []
    queue = list(chunks)

    async def receive():
        if queue:
            return queue.pop(0)
        return {"type":"http.disconnect"}

    async def send(message):
        sent.append(message)

    async def endpoint(scope, receive, send):
        received.append(await receive())
        await send({"type":"http.response.start","status":200,"headers":[]})
        await send({"type":"http.response.body","body":b"ok"})

    scope = {"type":"http","method":method,"path":path,"root_path":root_path,"headers":list(headers)}
    await limits.BodyLimitMiddleware(endpoint)(scope,receive,send)
    status = next((m["status"] for m in sent if m["type"]=="http.response.start"),None)
    return status,received


def body(value, more=False):
    return {"type":"http.request","body":value,"more_body":more}


@pytest.mark.asyncio
async def test_exact_limit_and_chunk_replay(monkeypatch):
    monkeypatch.setattr(limits,"DEFAULT_LIMIT",4)
    status,received=await exercise([body(b"ab",True),body(b"cd")],headers=[(b"content-length",b"4")])
    assert status==200 and received==[body(b"abcd")]


@pytest.mark.asyncio
@pytest.mark.parametrize("headers",[
    [(b"content-length",b"5")],
    [],
])
async def test_oversized_body_rejected_before_endpoint(monkeypatch,headers):
    monkeypatch.setattr(limits,"DEFAULT_LIMIT",4)
    status,received=await exercise([body(b"abc",True),body(b"de")],headers=headers)
    assert status==413 and not received


@pytest.mark.asyncio
@pytest.mark.parametrize("headers",[
    [(b"content-length",b"1"),(b"content-length",b"1")],
    [(b"content-length",b"-1")],
    [(b"content-length",b"abc")],
    [(b"content-length",b"2")],
])
async def test_invalid_length_rejected(headers):
    status,received=await exercise([body(b"a")],headers=headers)
    assert status==400 and not received


@pytest.mark.asyncio
async def test_pdf_budget_does_not_apply_to_other_routes(monkeypatch):
    monkeypatch.setattr(limits,"DEFAULT_LIMIT",4)
    monkeypatch.setattr(limits,"PDF_UPLOAD_LIMIT",8)
    for path,root in [("/rag/upload",""),("/rag/upload/",""),("/backend/rag/upload","/backend")]:
        assert (await exercise([body(b"12345678")],path=path,root_path=root))[0]==200
    assert (await exercise([body(b"123456789")],path="/rag/upload"))[0]==413
    assert (await exercise([body(b"12345")],path="/rag/upload-other"))[0]==413
    assert (await exercise([body(b"12345")],path="/rag/upload",method="GET"))[0]==413


@pytest.mark.asyncio
async def test_disconnect_does_not_run_endpoint():
    assert await exercise([body(b"part",True),{"type":"http.disconnect"}])==(None,[])


@pytest.mark.asyncio
async def test_read_timeout(monkeypatch):
    monkeypatch.setattr(limits,"READ_TIMEOUT",0.01)
    sent=[]
    async def receive():
        await asyncio.sleep(1)
    async def send(message):
        sent.append(message)
    endpoint=AsyncMock()
    await limits.BodyLimitMiddleware(endpoint)({"type":"http","method":"POST","path":"/auth/refresh","headers":[]},receive,send)
    assert sent[0]["status"]==408
    endpoint.assert_not_awaited()


def test_main_rejection_has_security_headers_and_cors(monkeypatch):
    monkeypatch.setattr(limits,"DEFAULT_LIMIT",8)
    result=TestClient(app).post("/auth/refresh",content=b"x"*9,headers={"Origin":"http://localhost:3000"})
    assert result.status_code==413
    assert result.headers["cache-control"]=="no-store"
    assert result.headers["x-content-type-options"]=="nosniff"
    assert result.headers["x-request-id"]
    assert result.headers["access-control-allow-origin"]=="http://localhost:3000"


@pytest.mark.asyncio
@pytest.mark.parametrize("declared", [b"", b" 1", b"+1", b"1,1", b"0"*21])
async def test_malformed_content_length_never_reaches_endpoint(declared):
    status, received = await exercise([body(b"a")], headers=[(b"Content-Length", declared)])
    assert status == 400
    assert not received


@pytest.mark.asyncio
async def test_underreported_body_length_rejected():
    status, received = await exercise([body(b"ab")], headers=[(b"content-length", b"1")])
    assert status == 400
    assert not received


@pytest.mark.asyncio
async def test_unexpected_asgi_message_rejected():
    status, received = await exercise([{"type": "unexpected.fixture"}])
    assert status == 400
    assert not received


@pytest.mark.asyncio
async def test_root_path_prefix_does_not_grant_upload_budget(monkeypatch):
    monkeypatch.setattr(limits, "DEFAULT_LIMIT", 4)
    monkeypatch.setattr(limits, "PDF_UPLOAD_LIMIT", 8)
    status, received = await exercise([body(b"12345")], path="/backend-other/rag/upload", root_path="/backend")
    assert status == 413
    assert not received


@pytest.mark.asyncio
@pytest.mark.parametrize("headers", [
    [(b"content-length", b"1"), (b"transfer-encoding", b"chunked")],
    [(b"Content-Length", b"1"), (b"Transfer-Encoding", b"chunked")],
])
async def test_conflicting_framing_rejected_before_endpoint(headers):
    status, received = await exercise([body(b"a")], headers=headers)
    assert status == 400
    assert not received


@pytest.mark.asyncio
async def test_chunked_body_without_content_length_remains_supported():
    status, received = await exercise([body(b"a", True), body(b"b")],
                                      headers=[(b"transfer-encoding", b"chunked")])
    assert status == 200
    assert received == [body(b"ab")]
