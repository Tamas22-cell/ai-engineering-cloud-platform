from agents.tool_agent import tools as quantum_tools
from agents.blockchain_mcp_adapter import get_blockchain_tools, TOOL_CONTRACTS


async def get_all_agent_tools():
    blockchain_tools = await get_blockchain_tools()
    safe_tools = [t for t in blockchain_tools if t.name in TOOL_CONTRACTS]
    return list(quantum_tools) + safe_tools
