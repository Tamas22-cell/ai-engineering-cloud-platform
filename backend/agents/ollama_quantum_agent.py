import httpx
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.graph import StateGraph, START, END, MessagesState
from langgraph.prebuilt import ToolNode
from agents.tool_agent import tools
from core.config import settings
from agents.llm_client import create_llm_client
import json

QUANTUM_MODEL = 'gpt-4.1-mini' if settings.environment.lower() in {'production', 'prod'} else 'qwen3:8b'

async def agent_node(state: MessagesState):
    definitions = [{"type": "function", "function": {"name": t.name, "description": t.description or t.name, "parameters": t.args_schema.model_json_schema() if hasattr(t.args_schema, "model_json_schema") else (t.args_schema if isinstance(t.args_schema, dict) else {"type": "object", "properties": {}})}} for t in tools]
    messages = [{"role": "system", "content": "Choose the appropriate tool. Do not invent arguments."}]
    for m in state["messages"]:
        if isinstance(m, HumanMessage):
            messages.append({"role": "user", "content": str(m.content)})
        elif isinstance(m, ToolMessage):
            messages.append({"role": "tool", "content": str(m.content)})
    if QUANTUM_MODEL == "gpt-4.1-mini":
        cloud_messages = [messages[0]]
        for m in state["messages"]:
            if isinstance(m, HumanMessage):
                cloud_messages.append({"role": "user", "content": str(m.content)})
            elif isinstance(m, AIMessage):
                entry = {"role": "assistant", "content": m.content or None}
                if m.tool_calls:
                    entry["tool_calls"] = [
                        {"id": t["id"], "type": "function", "function": {
                            "name": t["name"], "arguments": json.dumps(t["args"])}}
                        for t in m.tool_calls
                    ]
                cloud_messages.append(entry)
            elif isinstance(m, ToolMessage):
                cloud_messages.append({"role": "tool", "tool_call_id": m.tool_call_id,
                                       "content": str(m.content)})
        async with create_llm_client() as client:
            response = await client.chat.completions.create(
                model=QUANTUM_MODEL, messages=cloud_messages, tools=definitions,
                max_completion_tokens=800, parallel_tool_calls=False,
                tool_choice="none" if isinstance(state["messages"][-1], ToolMessage) else "auto",
            )
        message = response.choices[0].message
        calls = []
        for call in message.tool_calls or []:
            if call.function.name in {t.name for t in tools}:
                calls.append({"name": call.function.name, "args": json.loads(call.function.arguments),
                              "id": call.id, "type": "tool_call"})
        return {"messages": [AIMessage(content=message.content or "", tool_calls=calls)]}
    async with httpx.AsyncClient(timeout=180) as client:
        r = await client.post(settings.ollama_base_url.rstrip("/") + "/api/chat", json={"model": "qwen3:8b", "messages": messages, "tools": definitions, "stream": False, "think": False})
        r.raise_for_status()
        result = r.json()["message"]
    allowed = {t.name: t for t in tools}
    calls = []
    for i, call in enumerate(result.get("tool_calls", [])):
        fn = call.get("function", {})
        name = fn.get("name")
        if name not in allowed:
            continue
        args = fn.get("arguments", {})
        if not isinstance(args, dict):
            args = {}
        fields = set(allowed[name].args_schema.get("properties", {})) if isinstance(allowed[name].args_schema, dict) else (set(allowed[name].args_schema.model_fields) if allowed[name].args_schema else set())
        args = {k: v for k, v in args.items() if k in fields}
        calls.append({"name": name, "args": args, "id": call.get("id") or f"call-{i}", "type": "tool_call"})
    return {"messages": [AIMessage(content=result.get("content") or "", tool_calls=calls)]}

def route_tools(state: MessagesState):
    return "tools" if getattr(state["messages"][-1], "tool_calls", None) else END

graph = StateGraph(MessagesState)
graph.add_node("agent", agent_node)
graph.add_node("tools", ToolNode(tools))
graph.add_edge(START, "agent")
graph.add_conditional_edges("agent", route_tools)
graph.add_edge("tools", "agent")
ollama_quantum_agent = graph.compile()


