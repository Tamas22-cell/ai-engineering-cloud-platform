"""Bounded JSON-RPC client for the project's stateless JSON-response MCP server."""

import itertools
import json
import os
from typing import Any

import httpx
from langchain_core.tools import StructuredTool
from pydantic import ConfigDict, Field, create_model

from core.circuit_breaker import CircuitBreaker

_request_ids = itertools.count(1)
MAX_RESPONSE_BYTES = 256 * 1024
MAX_DISCOVERED_TOOLS = 64
_discovery_breaker = CircuitBreaker(failure_threshold=3, recovery_timeout=30, timeout=35)
_call_breaker = CircuitBreaker(failure_threshold=3, recovery_timeout=30, timeout=35)

# Use local descriptions and argument contracts, not remote prompt text or schemas.
# All current server tools are read-only; none send transactions or sign messages.
TOOL_CONTRACTS = {
    "platform_status": ("Check the blockchain MCP service status.", False),
    "bitcoin_latest_block": ("Get the latest Bitcoin block.", False),
    "bitcoin_wallet_balance": ("Read the balance of a public Bitcoin address.", True),
    "bitcoin_transaction_history": ("Read recent transactions of a public Bitcoin address.", True),
    "ethereum_latest_block": ("Get the latest Ethereum block.", False),
    "ethereum_wallet_balance": ("Read the balance of a public Ethereum address.", True),
    "solana_latest_slot": ("Get the latest Solana slot.", False),
    "solana_wallet_balance": ("Read the balance of a public Solana address.", True),
    "solana_recent_transactions": ("Read recent transactions of a public Solana address.", True),
}


class MCPProtocolError(RuntimeError):
    """Malformed or unexpected response from the configured MCP server."""


class MCPRemoteError(RuntimeError):
    """Remote tool failure; never include raw upstream data."""


def _blockchain_mcp_url() -> str:
    return os.getenv("BLOCKCHAIN_MCP_URL", "http://localhost:8001/mcp").rstrip("/")


def _parse_response(payload, request_id):
    if (not isinstance(payload, dict) or payload.get("jsonrpc") != "2.0"
            or type(payload.get("id")) is not int or payload["id"] != request_id
            or ("result" in payload) == ("error" in payload)):
        raise MCPProtocolError("Invalid MCP JSON-RPC envelope")
    if "error" in payload:
        raise MCPRemoteError("MCP request failed")
    result = payload["result"]
    if not isinstance(result, dict):
        raise MCPProtocolError("Invalid MCP result")
    return result


async def _rpc(method: str, params: dict[str, Any]) -> dict[str, Any]:
    request_id = next(_request_ids)
    async with httpx.AsyncClient(timeout=30, follow_redirects=False) as client:
        async with client.stream(
            "POST", _blockchain_mcp_url(),
            json={"jsonrpc": "2.0", "id": request_id, "method": method, "params": params},
            headers={"Accept": "application/json, text/event-stream"},
        ) as response:
            response.raise_for_status()
            if response.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
                raise MCPProtocolError("Expected MCP JSON response")
            body = bytearray()
            async for chunk in response.aiter_bytes():
                if len(body) + len(chunk) > MAX_RESPONSE_BYTES:
                    raise MCPProtocolError("MCP response exceeds size limit")
                body.extend(chunk)
    try:
        payload = json.loads(body)
    except (ValueError, UnicodeError):
        raise MCPProtocolError("Invalid MCP JSON response") from None
    return _parse_response(payload, request_id)


def _argument_model(name):
    fields = {"address": (str, Field(..., min_length=1, max_length=128))} if TOOL_CONTRACTS[name][1] else {}
    return create_model("MCP_" + name + "_Arguments", __config__=ConfigDict(extra="forbid", strict=True), **fields)


def _validate_discovery(result):
    definitions = result.get("tools")
    if not isinstance(definitions, list) or len(definitions) > MAX_DISCOVERED_TOOLS:
        raise MCPProtocolError("Invalid MCP tool list")
    names = []
    for definition in definitions:
        if not isinstance(definition, dict) or not isinstance(definition.get("name"), str):
            raise MCPProtocolError("Invalid MCP tool definition")
        name = definition["name"]
        if name not in TOOL_CONTRACTS:
            continue
        if name in names:
            raise MCPProtocolError("Duplicate MCP tool")
        schema = definition.get("inputSchema")
        if not isinstance(schema, dict) or schema.get("type") != "object":
            raise MCPProtocolError("Unsupported MCP input schema")
        properties = schema.get("properties", {})
        required = schema.get("required", [])
        expected = {"address"} if TOOL_CONTRACTS[name][1] else set()
        if (not isinstance(properties, dict) or not isinstance(required, list)
                or any(not isinstance(field, str) for field in required)
                or set(properties) != expected or set(required) != expected):
            raise MCPProtocolError("MCP tool contract changed")
        if expected and (not isinstance(properties["address"], dict)
                         or properties["address"].get("type") != "string"):
            raise MCPProtocolError("MCP address contract changed")
        names.append(name)
    if result.get("nextCursor"):
        raise MCPProtocolError("Paginated MCP discovery unsupported")
    if not names:
        raise MCPProtocolError("No allowed MCP tools found")
    return names


def _tool_output(result):
    if result.get("isError") is True:
        raise MCPRemoteError("MCP tool reported failure")
    if "isError" in result and type(result["isError"]) is not bool:
        raise MCPProtocolError("Invalid MCP tool status")
    structured = result.get("structuredContent")
    if isinstance(structured, dict) and structured:
        return json.dumps(structured, ensure_ascii=False, allow_nan=False)
    content = result.get("content")
    if not isinstance(content, list):
        raise MCPProtocolError("Missing MCP tool output")
    texts = [item["text"] for item in content if isinstance(item, dict)
             and item.get("type") == "text" and isinstance(item.get("text"), str)
             and item["text"].strip()]
    if not texts:
        raise MCPProtocolError("Empty MCP tool output")
    return "\n".join(texts)


async def _call_tool(name: str, arguments: dict[str, Any]) -> str:
    if name not in TOOL_CONTRACTS:
        raise ValueError("Unsupported MCP tool")
    validated = _argument_model(name).model_validate(arguments).model_dump()

    async def execute():
        result = await _rpc("tools/call", {"name": name, "arguments": validated})
        return _tool_output(result)

    return await _call_breaker.call(execute)


def _make_tool(name):
    # Bind the tool name in a closure, not in an argument the model can override.
    async def invoke(**arguments):
        return await _call_tool(name, arguments)

    return StructuredTool(
        name=name,
        description=TOOL_CONTRACTS[name][0],
        args_schema=_argument_model(name),
        coroutine=invoke,
    )


async def get_blockchain_tools() -> list[StructuredTool]:
    async def discover():
        return _validate_discovery(await _rpc("tools/list", {}))

    names = await _discovery_breaker.call(discover)
    return [_make_tool(name) for name in names]
