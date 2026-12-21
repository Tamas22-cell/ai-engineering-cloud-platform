"""Provider-free tool-call protocol and graph regression tests."""
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from agents.tool_call_protocol import validate_calls, ollama_messages, ToolProtocolError
from agents.tool_agent import tools
from agents import gpt_tool_agent as gpt
from agents import unified_agent as unified
from agents import ollama_quantum_agent as quantum


def call(name="add_numbers",args=None,call_id="c1"):
    return {"id":call_id,"function":{"name":name,"arguments":{"a":1,"b":2} if args is None else args}}


@pytest.mark.parametrize("bad",[
    call("unregistered"), call(args="not-json"), call(args="[]"),
    call(args='{"a":1,"a":2,"b":3}'), call(args={"a":1}),
    call(args={"a":1,"b":2,"extra":True}), call(args={"a":"1","b":2}),
    call(args={"a":True,"b":2}), call(args={"a":float("inf"),"b":2}),
    call(args='{"a":NaN,"b":2}'), call(call_id=" "),
    call(args={"a":1,"b":2,"extra":"x"*17000}),
    {"id":"c1","function":{"name":"quantum_bell"}},
    call("quantum_bell",{"extra":1}),
])
def test_bad_calls_rejected(bad):
    with pytest.raises(ToolProtocolError):
        validate_calls([bad],tools,[])


def test_batch_and_history_ids():
    with pytest.raises(ToolProtocolError):
        validate_calls([call(),call()],tools,[])
    earlier = AIMessage(content="",tool_calls=[{"name":"add_numbers","args":{"a":1,"b":2},"id":"c1","type":"tool_call"}])
    with pytest.raises(ToolProtocolError):
        validate_calls([call()],tools,[earlier])
    with pytest.raises(ToolProtocolError):
        validate_calls([call(call_id=str(i)) for i in range(9)],tools,[])
    with pytest.raises(ToolProtocolError):
        validate_calls([call(call_id=None)],tools,[])
    calls = validate_calls([call(call_id=None),call(call_id=None)],tools,[],allow_missing_id=True)
    assert calls[0]["id"] != calls[1]["id"]


def test_valid_call_and_serialization():
    validated = validate_calls([call(args='{"a":1,"b":2}')],tools,[])
    assert validated[0]["args"]=={"a":1,"b":2}
    history = ollama_messages([HumanMessage(content="sum"),AIMessage(content="",tool_calls=validated),ToolMessage(content="3",name="add_numbers",tool_call_id="c1")],"system")
    assert history[2]["tool_calls"][0]["function"]["arguments"] == {"a":1,"b":2}
    assert history[3]["tool_name"]=="add_numbers"


@pytest.mark.asyncio
async def test_openai_graph_rejects_mixed_batch_before_dispatch(monkeypatch):
    from agents import gpt_tool_agent as module
    monkeypatch.setattr(module.settings,"llm_provider","openai")
    reply = SimpleNamespace(output=[
        SimpleNamespace(type="function_call",name="add_numbers",arguments='{"a":1,"b":2}',call_id="valid"),
        SimpleNamespace(type="function_call",name="unregistered",arguments="{}",call_id="invalid"),
    ])
    create = AsyncMock(return_value=reply)
    monkeypatch.setattr(module,"create_llm_client",lambda:SimpleNamespace(responses=SimpleNamespace(create=create)))
    with pytest.raises(ToolProtocolError):
        await module.gpt_tool_agent.ainvoke({"messages":[HumanMessage(content="fixture")]})
    assert create.await_count==1


@pytest.mark.asyncio
@pytest.mark.parametrize("mode",["unified","quantum"])
async def test_ollama_graph_rejects_unknown_tool(monkeypatch,mode):
    requests=[]
    class Client:
        async def __aenter__(self): return self
        async def __aexit__(self,*args): return False
        async def post(self,url,*,json):
            requests.append(json)
            return SimpleNamespace(raise_for_status=lambda:None,json=lambda:{"message":{"content":"false success","tool_calls":[call("unknown",{})]}})
    mod = unified if mode=="unified" else quantum
    monkeypatch.setattr(mod,"httpx",SimpleNamespace(AsyncClient=lambda **kwargs:Client()))
    if mode=="unified":
        monkeypatch.setattr(mod.settings,"llm_provider","ollama")
        monkeypatch.setattr(mod,"get_all_agent_tools",AsyncMock(return_value=tools))
        graph = await mod.create_unified_agent()
    else:
        monkeypatch.setattr(mod,"QUANTUM_MODEL","qwen3:8b")
        graph = mod.ollama_quantum_agent
    with pytest.raises(ToolProtocolError):
        await graph.ainvoke({"messages":[HumanMessage(content="fixture")]})
    assert len(requests)==1
