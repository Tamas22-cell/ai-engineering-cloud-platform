from pathlib import Path

import yaml

from agents.blockchain_mcp_adapter import _blockchain_mcp_url


def test_blockchain_mcp_url_uses_localhost_by_default(monkeypatch):
    monkeypatch.delenv("BLOCKCHAIN_MCP_URL", raising=False)

    assert _blockchain_mcp_url() == "http://localhost:8001/mcp"


def test_blockchain_mcp_url_accepts_container_service_name(monkeypatch):
    monkeypatch.setenv("BLOCKCHAIN_MCP_URL", "http://mcp:8001/mcp/")

    assert _blockchain_mcp_url() == "http://mcp:8001/mcp"


def test_compose_mcp_override_routes_backend_to_mcp_service():
    compose_path = Path(__file__).parents[1] / "docker-compose.mcp.yml"
    compose = yaml.safe_load(compose_path.read_text(encoding="utf-8-sig"))
    services = compose["services"]

    assert services["backend"]["environment"]["BLOCKCHAIN_MCP_URL"] == "http://mcp:8001/mcp"
    base_compose = yaml.safe_load((compose_path.parent / "docker-compose.yml").read_text(encoding="utf-8-sig"))
    assert "MONITORING_API_KEY=${MONITORING_API_KEY:-}" in base_compose["services"]["backend"]["environment"]
    assert services["backend"]["depends_on"]["mcp"]["condition"] == "service_started"
    assert "build" in services["mcp"]


from unittest.mock import AsyncMock

import httpx
import pytest
from pydantic import ValidationError

from agents import blockchain_mcp_adapter as mcp
from core.circuit_breaker import CircuitBreaker, CircuitOpenError, CircuitState


@pytest.fixture(autouse=True)
def isolated_breakers(monkeypatch):
    monkeypatch.setattr(mcp, "_discovery_breaker", CircuitBreaker(3, 30, 35))
    monkeypatch.setattr(mcp, "_call_breaker", CircuitBreaker(3, 30, 35))


def definition(name, address=False):
    return {"name": name, "description": "Untrusted remote description",
            "inputSchema": {"type": "object",
                            "properties": {"address":{"type":"string"}} if address else {},
                            "required": ["address"] if address else []}}


@pytest.mark.parametrize("payload", [
    None, {"jsonrpc":"1.0","id":7,"result":{}},
    {"jsonrpc":"2.0","id":8,"result":{}},
    {"jsonrpc":"2.0","id":True,"result":{}},
    {"jsonrpc":"2.0","id":7,"result":{},"error":{}},
    {"jsonrpc":"2.0","id":7,"result":[]},
    {"jsonrpc":"2.0","id":7},
])
def test_invalid_rpc_envelopes(payload):
    with pytest.raises(mcp.MCPProtocolError):
        mcp._parse_response(payload, 7)


def test_remote_error_does_not_expose_raw_details():
    with pytest.raises(mcp.MCPRemoteError, match="^MCP request failed$"):
        mcp._parse_response({"jsonrpc":"2.0","id":7,"error":{"message":"private fixture"}}, 7)


@pytest.mark.asyncio
async def test_rpc_checks_response_id_and_stream_limit(monkeypatch):
    original = httpx.AsyncClient
    requests = []
    def handler(request):
        import json
        payload = json.loads(request.content)
        requests.append(payload)
        if len(requests) == 1:
            return httpx.Response(200, json={"jsonrpc":"2.0","id":payload["id"],"result":{"tools":[]}})
        return httpx.Response(200, content=b"x"*(mcp.MAX_RESPONSE_BYTES+1),
                              headers={"content-type":"application/json"})
    monkeypatch.setattr(mcp.httpx, "AsyncClient", lambda **kw: original(transport=httpx.MockTransport(handler), **kw))
    assert await mcp._rpc("tools/list", {}) == {"tools":[]}
    with pytest.raises(mcp.MCPProtocolError, match="size limit"):
        await mcp._rpc("tools/list", {})
    assert requests[0]["id"] != requests[1]["id"]


@pytest.mark.asyncio
async def test_discovery_ignores_unknown_tools_and_untrusted_descriptions(monkeypatch):
    rpc = AsyncMock(return_value={"tools":[definition("bitcoin_wallet_balance", True),
                                           definition("transfer_funds")]})
    monkeypatch.setattr(mcp, "_rpc", rpc)
    tools = await mcp.get_blockchain_tools()
    assert [t.name for t in tools] == ["bitcoin_wallet_balance"]
    assert tools[0].description == mcp.TOOL_CONTRACTS["bitcoin_wallet_balance"][0]
    with pytest.raises(ValidationError):
        await tools[0].ainvoke({"address":"fixture","_tool_name":"transfer_funds"})
    rpc.assert_awaited_once()


@pytest.mark.parametrize("definitions", [
    [definition("bitcoin_wallet_balance")],
    [definition("platform_status", True)],
    [definition("platform_status"),definition("platform_status")],
    [definition("unknown")],
])
def test_discovery_rejects_changed_or_empty_contract(definitions):
    with pytest.raises(mcp.MCPProtocolError):
        mcp._validate_discovery({"tools":definitions})


@pytest.mark.asyncio
async def test_valid_call_uses_bound_name_and_validated_arguments(monkeypatch):
    rpc = AsyncMock(return_value={"structuredContent":{"balance":0},"isError":False})
    monkeypatch.setattr(mcp, "_rpc", rpc)
    tool = mcp._make_tool("bitcoin_wallet_balance")
    assert await tool.ainvoke({"address":"fixture"}) == '{"balance": 0}'
    rpc.assert_awaited_once_with("tools/call", {"name":"bitcoin_wallet_balance","arguments":{"address":"fixture"}})


@pytest.mark.asyncio
async def test_invalid_args_never_reach_mcp(monkeypatch):
    rpc = AsyncMock()
    monkeypatch.setattr(mcp, "_rpc", rpc)
    for args in ({}, {"address":123}, {"address":"x"*129}, {"address":"x","extra":True}):
        with pytest.raises(ValidationError):
            await mcp._call_tool("bitcoin_wallet_balance", args)
    rpc.assert_not_awaited()
    assert mcp._call_breaker.failures == 0


@pytest.mark.parametrize("result", [{"isError":True,"content":[{"type":"text","text":"private fixture"}]},
                                  {"content":[]}, {"isError":"false","content":[]}])
def test_failed_or_empty_tool_results_are_rejected(result):
    with pytest.raises((mcp.MCPRemoteError,mcp.MCPProtocolError)):
        mcp._tool_output(result)


@pytest.mark.asyncio
async def test_discovery_breaker_opens_and_recovers_independent_of_calls(monkeypatch):
    rpc = AsyncMock(side_effect=mcp.MCPProtocolError("fixture"))
    monkeypatch.setattr(mcp, "_rpc", rpc)
    for _ in range(3):
        with pytest.raises(mcp.MCPProtocolError):
            await mcp.get_blockchain_tools()
    assert mcp._discovery_breaker.state == CircuitState.OPEN
    assert mcp._call_breaker.state == CircuitState.CLOSED
    with pytest.raises(CircuitOpenError):
        await mcp.get_blockchain_tools()
    assert rpc.await_count == 3
    mcp._discovery_breaker.opened_at -= mcp._discovery_breaker.recovery_timeout
    rpc.side_effect = None
    rpc.return_value = {"tools":[definition("platform_status")]}
    assert [tool.name for tool in await mcp.get_blockchain_tools()] == ["platform_status"]
    assert mcp._discovery_breaker.state == CircuitState.CLOSED


@pytest.mark.asyncio
async def test_call_breaker_counts_failed_tool_outputs(monkeypatch):
    rpc = AsyncMock(return_value={"isError":True})
    monkeypatch.setattr(mcp, "_rpc", rpc)
    for _ in range(3):
        with pytest.raises(mcp.MCPRemoteError):
            await mcp._call_tool("platform_status", {})
    with pytest.raises(CircuitOpenError):
        await mcp._call_tool("platform_status", {})
    assert rpc.await_count == 3
    assert mcp._discovery_breaker.state == CircuitState.CLOSED
