"""Validate provider tool calls before dispatching any of the batch."""
import json
from uuid import uuid4

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from pydantic import BaseModel

MAX_CALLS = 8
MAX_ARGUMENT_BYTES = 16384


class ToolProtocolError(RuntimeError):
    pass


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def _reject_constant(_value):
    raise ValueError("Nonfinite JSON number")


def validate_calls(raw_calls, tools, messages, *, allow_missing_id=False):
    """Accept only registered tools and exact, strictly validated arguments."""
    if raw_calls is None:
        return []
    if not isinstance(raw_calls, list) or len(raw_calls) > MAX_CALLS:
        raise ToolProtocolError("Invalid tool call batch")
    allowed = {tool.name: tool for tool in tools}
    if len(allowed) != len(tools):
        raise ToolProtocolError("Duplicate registered tool name")
    used_ids = {
        call["id"]
        for message in messages if isinstance(message, AIMessage)
        for call in message.tool_calls if call.get("id")
    }
    calls = []
    for raw in raw_calls:
        try:
            if not isinstance(raw, dict):
                raise ValueError("Invalid tool call")
            function = raw["function"]
            if not isinstance(function, dict):
                raise ValueError("Invalid function")
            name = function["name"]
            if not isinstance(name, str) or name not in allowed:
                raise ValueError("Unknown tool")
            args = function["arguments"]
            if isinstance(args, str):
                if len(args.encode("utf-8")) > MAX_ARGUMENT_BYTES:
                    raise ValueError("Argument size")
                args = json.loads(args, object_pairs_hook=_unique_pairs, parse_constant=_reject_constant)
            if not isinstance(args, dict):
                raise ValueError("Expected object arguments")
            if len(json.dumps(args, allow_nan=False).encode("utf-8")) > MAX_ARGUMENT_BYTES:
                raise ValueError("Argument size")
            schema = allowed[name].args_schema
            # All registered tools currently use local Pydantic schemas.
            # Unsupported schemas fail closed rather than bypass validation.
            if not isinstance(schema, type) or not issubclass(schema, BaseModel):
                raise ValueError("Unsupported tool schema")
            if set(args) - set(schema.model_fields):
                raise ValueError("Unknown argument")
            schema.model_validate(args, strict=True)
            call_id = raw.get("id")
            if call_id is None and allow_missing_id:
                call_id = "local-" + uuid4().hex
            if (not isinstance(call_id, str) or not 1 <= len(call_id) <= 128
                    or any(c.isspace() or ord(c) < 33 or ord(c) == 127 for c in call_id)
                    or call_id in used_ids):
                raise ValueError("Invalid or duplicate call identifier")
            used_ids.add(call_id)
            calls.append({"name":name,"args":args,"id":call_id,"type":"tool_call"})
        except (ValueError,TypeError,KeyError,OverflowError,RecursionError):
            raise ToolProtocolError("Invalid or unsupported tool call") from None
    return calls


def ollama_messages(messages, instructions):
    """Preserve assistant calls and named tool results in Ollama history."""
    result = [{"role":"system","content":instructions}]
    for message in messages:
        if isinstance(message, HumanMessage):
            result.append({"role":"user","content":str(message.content)})
        elif isinstance(message, AIMessage):
            entry = {"role":"assistant","content":str(message.content or "")}
            if message.tool_calls:
                entry["tool_calls"] = [
                    {"type":"function","function":{"name":call["name"],"arguments":call["args"]}}
                    for call in message.tool_calls
                ]
            result.append(entry)
        elif isinstance(message, ToolMessage):
            result.append({"role":"tool","tool_name":message.name or "","content":str(message.content)})
    return result
