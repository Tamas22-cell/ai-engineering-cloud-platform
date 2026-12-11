
import json
import os
import xml.etree.ElementTree as ET

import httpx
import structlog
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.tools import tool
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode

from agents.llm_client import create_huggingface_client, create_llm_client
from agents.tools.calculator import add_numbers, multiply_numbers
from agents.qaoa_tool import qaoa_optimize
from agents.vqe_tool import vqe_optimize
from core.config import settings


@tool
async def inspect_project_github() -> str:
    """Read the latest public GitHub repository metadata and commits for this AI Engineering project. Read-only; no credentials or arbitrary URLs."""
    base = "https://api.github.com/repos/Tamas22-cell/ai-engineering-cloud-platform"
    feed_url = "https://github.com/Tamas22-cell/ai-engineering-cloud-platform/commits/main.atom"
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "ai-engineering-cloud-platform-agent",
    }
    token = os.getenv("GITHUB_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"

    try:
        async with httpx.AsyncClient(
            timeout=12.0,
            follow_redirects=True,
            headers=headers,
        ) as client:
            response = await client.get(
                base + "/commits",
                params={"per_page": 5},
            )

            if response.status_code in (403, 429):
                feed_response = await client.get(
                    feed_url,
                    headers={
                        "Accept": "application/atom+xml",
                        "User-Agent": "ai-engineering-cloud-platform-agent",
                    },
                )
                feed_response.raise_for_status()

                root = ET.fromstring(feed_response.text)
                ns = {"atom": "http://www.w3.org/2005/Atom"}
                commits = []

                for entry in root.findall("atom:entry", ns)[:5]:
                    url = entry.findtext(
                        "atom:id", default="", namespaces=ns
                    )
                    sha = url.rstrip("/").split("/")[-1]

                    if len(sha) != 40 or any(
                        ch not in "0123456789abcdef"
                        for ch in sha.lower()
                    ):
                        raise ValueError(
                            "Unexpected GitHub feed commit identifier"
                        )

                    commits.append({
                        "sha": sha[:12],
                        "message": entry.findtext(
                            "atom:title", default="", namespaces=ns
                        ).strip()[:200],
                        "date": entry.findtext(
                            "atom:updated", default="", namespaces=ns
                        ),
                    })

                if not commits:
                    raise ValueError("No commits found in GitHub Atom feed")

                structlog.get_logger().info(
                    "github_tool_atom_fallback",
                    count=len(commits),
                )

                return json.dumps({
                    "repository": "Tamas22-cell/ai-engineering-cloud-platform",
                    "latest_commits": commits,
                    "source": feed_url,
                }, ensure_ascii=False)

            response.raise_for_status()
            data = response.json()

            if not isinstance(data, list):
                raise ValueError("Unexpected GitHub API response")

            commits = [{
                "sha": c["sha"][:12],
                "message": c["commit"]["message"].split("\n")[0][:200],
                "date": c["commit"]["committer"]["date"],
            } for c in data[:5]]

            return json.dumps({
                "repository": "Tamas22-cell/ai-engineering-cloud-platform",
                "latest_commits": commits,
                "source": base + "/commits",
            }, ensure_ascii=False)

    except httpx.HTTPStatusError as exc:
        structlog.get_logger().warning(
            "github_tool_http_error",
            status_code=exc.response.status_code,
        )
        return json.dumps({
            "error": "GitHub request failed",
            "status_code": exc.response.status_code,
        })

    except (
        httpx.HTTPError,
        ET.ParseError,
        ValueError,
        KeyError,
        TypeError,
    ) as exc:
        structlog.get_logger().warning(
            "github_tool_error",
            error_type=type(exc).__name__,
        )
        return json.dumps({
            "error": "GitHub data unavailable",
            "error_type": type(exc).__name__,
        })


TOOLS = [
    add_numbers,
    multiply_numbers,
    inspect_project_github,
    qaoa_optimize,
    vqe_optimize,
]

TOOL_DEFINITIONS = [
    {
        "type": "function",
        "name": "add_numbers",
        "description": "Add two numbers.",
        "parameters": {
            "type": "object",
            "properties": {
                "a": {"type": "number"},
                "b": {"type": "number"},
            },
            "required": ["a", "b"],
            "additionalProperties": False,
        },
        "strict": True,
    },
    {
        "type": "function",
        "name": "multiply_numbers",
        "description": (
            "Multiply two numbers. Use this tool for multiplication "
            "instead of repeated addition."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "a": {"type": "number"},
                "b": {"type": "number"},
            },
            "required": ["a", "b"],
            "additionalProperties": False,
        },
        "strict": True,
    },
    {
        "type": "function",
        "name": "inspect_project_github",
        "description": (
            "Retrieve real public GitHub repository metadata and "
            "the latest five commits for the AI Engineering Cloud "
            "Platform. Use for project status questions; "
            "do not invent results."
        ),
        "parameters": {
            "type": "object",
            "properties": {},
            "required": [],
            "additionalProperties": False,
        },
        "strict": True,
    },

    {
        "type": "function",
        "name": "qaoa_optimize",
        "description": "Execute the real QAOA algorithm on the built-in three-node Max-Cut problem. The tool takes no arguments; do not claim a two-node problem was solved.",
        "parameters": {"type": "object", "properties": {}, "required": [], "additionalProperties": False},
        "strict": True,
    },
    {
        "type": "function",
        "name": "vqe_optimize",
        "description": "Execute the real VQE algorithm to estimate the ground-state energy of the built-in two-qubit Hamiltonian. Takes no arguments.",
        "parameters": {"type": "object", "properties": {}, "required": [], "additionalProperties": False},
        "strict": True,
    },
]


def route_tools(state: MessagesState):
    last = state["messages"][-1]
    return "tools" if getattr(last, "tool_calls", None) else END


SYSTEM_INSTRUCTIONS = (
    "You are a helpful AI agent with access to tools. "
    "For arithmetic, select the matching calculator tool and call it once. "
    "For QAOA or Max-Cut requests call qaoa_optimize. For VQE or ground-state "
    "energy requests call vqe_optimize. Report the actual tool output and "
    "state that QAOA uses the built-in three-node problem. "
    "Use multiply_numbers for multiplication and add_numbers for addition. "
    "After receiving a tool result, provide the final answer without "
    "repeating the same call."
)


async def call_model(state: MessagesState):
    provider = settings.llm_provider.lower()

    if provider == "ollama":
        return await call_ollama_model(state)

    if provider == "openai":
        return await call_openai_model(state)

    if provider == "huggingface":
        return await call_huggingface_model(state)

    raise RuntimeError("Unsupported LLM provider")


async def call_ollama_model(state: MessagesState):
    messages = [{
        "role": "system",
        "content": SYSTEM_INSTRUCTIONS,
    }]

    for message in state["messages"]:
        if isinstance(message, HumanMessage):
            messages.append({
                "role": "user",
                "content": str(message.content),
            })

        elif isinstance(message, AIMessage):
            assistant_message = {
                "role": "assistant",
                "content": str(message.content or ""),
            }

            if message.tool_calls:
                assistant_message["tool_calls"] = [
                    {
                        "type": "function",
                        "function": {
                            "name": call["name"],
                            "arguments": call["args"],
                        },
                    }
                    for call in message.tool_calls
                ]

            messages.append(assistant_message)

        elif isinstance(message, ToolMessage):
            messages.append({
                "role": "tool",
                "tool_name": message.name or "",
                "content": str(message.content),
            })

    ollama_tools = [
        {
            "type": "function",
            "function": {
                "name": definition["name"],
                "description": definition["description"],
                "parameters": definition["parameters"],
            },
        }
        for definition in TOOL_DEFINITIONS
    ]

    async with httpx.AsyncClient(timeout=120.0) as client:
        response = await client.post(
            f"{settings.ollama_base_url.rstrip('/')}/api/chat",
            json={
                "model": settings.ollama_model,
                "messages": messages,
                "tools": ollama_tools,
                "stream": False,
                "options": {"num_predict": 300},
            },
        )
        response.raise_for_status()
        data = response.json()

    answer = data.get("message", {})
    tool_calls = []

    for index, call in enumerate(answer.get("tool_calls") or []):
        function = call.get("function", {})
        arguments = function.get("arguments", {})

        if isinstance(arguments, str):
            arguments = json.loads(arguments)

        tool_calls.append({
            "name": function["name"],
            "args": arguments,
            "id": call.get("id") or f"ollama-call-{index}",
            "type": "tool_call",
        })

    structlog.get_logger().info(
        "agent_tool_llm_token_usage",
        model=settings.ollama_model,
        input_tokens=data.get("prompt_eval_count", 0),
        output_tokens=data.get("eval_count", 0),
    )

    return {
        "messages": [
            AIMessage(
                content=answer.get("content") or "",
                tool_calls=tool_calls,
            )
        ]
    }


async def call_openai_model(state: MessagesState):
    client = create_llm_client()
    input_items = []

    for message in state["messages"]:
        if isinstance(message, HumanMessage):
            input_items.append({
                "role": "user",
                "content": message.content,
            })

        elif isinstance(message, ToolMessage):
            input_items.append({
                "type": "function_call_output",
                "call_id": message.tool_call_id,
                "output": str(message.content),
            })

        elif isinstance(message, AIMessage):
            for call in message.tool_calls:
                input_items.append({
                    "type": "function_call",
                    "name": call["name"],
                    "arguments": json.dumps(call["args"]),
                    "call_id": call["id"],
                })

            if message.content:
                input_items.append({
                    "role": "assistant",
                    "content": message.content,
                })

    response = await client.responses.create(
        model="gpt-4.1-mini",
        instructions=SYSTEM_INSTRUCTIONS,
        input=input_items,
        tools=TOOL_DEFINITIONS,
        max_output_tokens=300,
    )

    usage = getattr(response, "usage", None)

    if usage is not None:
        structlog.get_logger().info(
            "agent_tool_llm_token_usage",
            model="gpt-4.1-mini",
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
            total_tokens=usage.total_tokens,
        )

    tool_calls = []
    texts = []

    for item in response.output:
        if item.type == "function_call":
            tool_calls.append({
                "name": item.name,
                "args": json.loads(item.arguments),
                "id": item.call_id,
                "type": "tool_call",
            })

        elif item.type == "message":
            for content in item.content:
                if content.type == "output_text":
                    texts.append(content.text)

    return {
        "messages": [
            AIMessage(
                content="\n".join(texts),
                tool_calls=tool_calls,
            )
        ]
    }


async def call_huggingface_model(state: MessagesState):
    client = create_huggingface_client()
    messages = [{"role": "system", "content": SYSTEM_INSTRUCTIONS}]

    for message in state["messages"]:
        if isinstance(message, HumanMessage):
            messages.append({"role": "user", "content": str(message.content)})
        elif isinstance(message, AIMessage):
            assistant_message = {
                "role": "assistant",
                "content": str(message.content or ""),
            }
            if message.tool_calls:
                assistant_message["tool_calls"] = [
                    {
                        "id": call["id"],
                        "type": "function",
                        "function": {
                            "name": call["name"],
                            "arguments": json.dumps(call["args"]),
                        },
                    }
                    for call in message.tool_calls
                ]
            messages.append(assistant_message)
        elif isinstance(message, ToolMessage):
            messages.append({
                "role": "tool",
                "tool_call_id": message.tool_call_id,
                "content": str(message.content),
            })

    tools = [
        {
            "type": "function",
            "function": {
                "name": definition["name"],
                "description": definition["description"],
                "parameters": definition["parameters"],
            },
        }
        for definition in TOOL_DEFINITIONS
    ]

    response = await client.chat.completions.create(
        model=settings.hf_model,
        messages=messages,
        tools=tools,
        tool_choice="auto",
        max_tokens=300,
    )
    choice = response.choices[0].message
    tool_calls = []

    for index, call in enumerate(choice.tool_calls or []):
        arguments = call.function.arguments or "{}"
        if isinstance(arguments, str):
            arguments = json.loads(arguments)
        tool_calls.append({
            "name": call.function.name,
            "args": arguments,
            "id": call.id or f"huggingface-call-{index}",
            "type": "tool_call",
        })

    usage = response.usage
    if usage is not None:
        structlog.get_logger().info(
            "agent_tool_llm_token_usage",
            model=settings.hf_model,
            input_tokens=usage.prompt_tokens,
            output_tokens=usage.completion_tokens,
            total_tokens=usage.total_tokens,
        )

    return {
        "messages": [
            AIMessage(
                content=choice.content or "",
                tool_calls=tool_calls,
            )
        ]
    }


graph = StateGraph(MessagesState)
graph.add_node("agent", call_model)
graph.add_node("tools", ToolNode(TOOLS))

graph.add_edge(START, "agent")
graph.add_conditional_edges("agent", route_tools)
graph.add_edge("tools", "agent")

gpt_tool_agent = graph.compile()


async def run_gpt_tool_agent(message: str):
    """Run the tool agent with a bounded number of graph steps."""
    request = message.casefold()

    if any(
        word in request
        for word in ("github", "repository", "repo")
    ) and any(
        word in request
        for word in ("commit", "sha", "repository", "repo", "github")
    ):
        raw = await inspect_project_github.ainvoke({})
        data = json.loads(raw)

        if "error" in data:
            answer = (
                "GitHub API lekérdezés sikertelen: "
                + json.dumps(data, ensure_ascii=False)
            )
        else:
            lines = [
                f"Repository: {data['repository']}",
                "Utolsó 5 commit:",
            ]

            for commit in data["latest_commits"]:
                lines.append(
                    f"- {commit['sha']} | "
                    f"{commit['date']} | {commit['message']}"
                )

            lines.append(f"Forrás: {data['source']}")
            answer = "\n".join(lines)

        return {
            "messages": [
                HumanMessage(content=message),
                ToolMessage(
                    content=raw,
                    tool_call_id="github-inspection",
                ),
                AIMessage(content=answer),
            ]
        }

    return await gpt_tool_agent.ainvoke(
        {"messages": [HumanMessage(content=message)]},
        config={"recursion_limit": 10},
    )
