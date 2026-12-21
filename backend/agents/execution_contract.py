"""Validate final graph output before reporting a successful agent run."""


class AgentResultError(RuntimeError):
    pass


def extract_agent_result(result):
    if not isinstance(result, dict):
        raise AgentResultError("Invalid graph output")
    messages = result.get("messages")
    if not isinstance(messages, (list, tuple)) or not messages:
        raise AgentResultError("Missing messages")
    final = messages[-1]
    if getattr(final, "type", None) != "ai" or getattr(final, "tool_calls", None) or getattr(final, "invalid_tool_calls", None):
        raise AgentResultError("Missing completed assistant response")
    tools = []
    for message in messages:
        if getattr(message, "type", None) != "tool":
            continue
        if getattr(message, "status", None) == "error":
            raise AgentResultError("Tool reported failure")
        name = getattr(message, "name", None)
        if not isinstance(name, str) or not name.strip():
            raise AgentResultError("Missing tool name")
        tools.append(name)
    content = getattr(final, "content", None)
    if isinstance(content, str):
        answer = content
    elif isinstance(content, list):
        # Keep only text blocks; reasoning-only and tool-call blocks are not answers.
        answer = "\n".join(
            part if isinstance(part, str) else part["text"]
            for part in content
            if isinstance(part, str) or (
                isinstance(part, dict) and part.get("type") == "text"
                and isinstance(part.get("text"), str)
            )
        )
    else:
        raise AgentResultError("Invalid assistant content")
    if not answer.strip():
        raise AgentResultError("Empty assistant response")
    return answer, tools
