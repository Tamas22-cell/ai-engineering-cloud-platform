import httpx
from agents.tool_call_protocol import validate_calls, ollama_messages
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
    messages = ollama_messages(state["messages"], "Choose the appropriate tool. Do not invent arguments.")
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
        calls = validate_calls([
            {"id": call.id, "function":{"name": call.function.name, "arguments": call.function.arguments}}
            for call in message.tool_calls or []
        ], tools, state["messages"])
        return {"messages": [AIMessage(content=message.content or "", tool_calls=calls)]}
    async with httpx.AsyncClient(timeout=180) as client:
        r = await client.post(settings.ollama_base_url.rstrip("/") + "/api/chat", json={"model": "qwen3:8b", "messages": messages, "tools": definitions, "stream": False, "think": False})
        r.raise_for_status()
        result = r.json()["message"]
    calls = validate_calls(result.get("tool_calls"), tools, state["messages"], allow_missing_id=True)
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


