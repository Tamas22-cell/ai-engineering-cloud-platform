from agents.vqe_tool import vqe_optimize
from agents.qaoa_tool import qaoa_optimize
from langgraph.prebuilt import ToolNode
from langgraph.graph import StateGraph, START, END, MessagesState
from langchain_core.messages import AIMessage, ToolMessage

from agents.tools.calculator import add_numbers


from agents.quantum_tool import quantum_bell

from agents.quantum_ai_tools import quantum_ai_tools

tools = [add_numbers, quantum_bell, qaoa_optimize, vqe_optimize] + quantum_ai_tools
tool_node = ToolNode(tools)


async def agent_node(state: MessagesState):
    """Route user requests to registered tools without an LLM."""
    last_message = state["messages"][-1]

    if isinstance(last_message, ToolMessage):
        return {
            "messages": [
                AIMessage(content=f"{'Calculation result' if getattr(last_message, 'name', None) == 'add_numbers' else 'Tool result'}: {last_message.content}")
            ]
        }

    prompt = str(last_message.content).lower()

    if any(word in prompt for word in ("qaoa", "max-cut", "maxcut")):
        name, args = "qaoa_optimize", {}
    elif any(word in prompt for word in ("vqe", "ground state", "energy")):
        name, args = "vqe_optimize", {}
    elif any(word in prompt for word in ("quantum", "bell", "qubit")):
        name, args = "quantum_bell", {}
    else:
        name, args = "add_numbers", {"a": 12, "b": 8}

    return {
        "messages": [
            AIMessage(
                content="",
                tool_calls=[{
                    "name": name,
                    "args": args,
                    "id": "selected-tool-1",
                    "type": "tool_call",
                }],
            )
        ]
    }


def route_tools(state: MessagesState):
    last_message = state["messages"][-1]
    return "tools" if getattr(last_message, "tool_calls", None) else END


graph = StateGraph(MessagesState)
graph.add_node("agent", agent_node)
graph.add_node("tools", tool_node)
graph.add_edge(START, "agent")
graph.add_conditional_edges("agent", route_tools)
graph.add_edge("tools", "agent")

tool_agent = graph.compile()

