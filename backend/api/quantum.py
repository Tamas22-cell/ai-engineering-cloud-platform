from core.rate_limit import rate_limit
from fastapi import Depends
from core.dependencies import get_current_user
from fastapi import APIRouter
from agents.quantum_agent import create_bell_circuit

router = APIRouter(prefix="/quantum", tags=["Quantum"])

@router.get("/bell")
def bell_circuit():
    return create_bell_circuit()

from fastapi import Query
from agents.quantum_simulator import simulate_bell


@router.get("/simulate", dependencies=[Depends(get_current_user), Depends(rate_limit(30))])
def quantum_simulation(
    shots: int = Query(default=1024, ge=1, le=8192)
):
    return simulate_bell(shots)
from fastapi import Depends

from core.dependencies import get_current_user
from agents.quantum_portfolio import optimize_portfolio
from agents.vqe_agent import run_vqe
from agents.qaoa_agent import run_qaoa
from agents.quantum_ml import run_qml
from agents.quantum_teleportation import run_teleportation
from agents.quantum_noise import run_noise_simulation


@router.get("/portfolio", dependencies=[Depends(get_current_user), Depends(rate_limit(10))])
def portfolio():
    return optimize_portfolio()


@router.get("/vqe", dependencies=[Depends(get_current_user), Depends(rate_limit(10))])
def vqe():
    return run_vqe()


@router.get("/qaoa", dependencies=[Depends(get_current_user), Depends(rate_limit(10))])
def qaoa():
    return run_qaoa()


@router.get("/qml", dependencies=[Depends(get_current_user), Depends(rate_limit(10))])
def qml():
    return run_qml()


@router.get("/teleportation", dependencies=[Depends(get_current_user), Depends(rate_limit(30))])
def teleportation():
    return run_teleportation()


@router.get("/noise", dependencies=[Depends(get_current_user), Depends(rate_limit(20))])
def noise(error_rate: float = Query(0.05, ge=0, le=0.3)):
    return run_noise_simulation(error_rate)

from pydantic import BaseModel, Field
from langchain_core.messages import HumanMessage
from agents.ollama_quantum_agent import ollama_quantum_agent, QUANTUM_MODEL


class QuantumAgentRequest(BaseModel):
    task: str = Field(min_length=3, max_length=1000)


@router.post(
    "/agent",
    dependencies=[
        Depends(get_current_user),
        Depends(rate_limit(5)),
    ],
)
async def quantum_agent(request: QuantumAgentRequest):
    result = await ollama_quantum_agent.ainvoke(
        {"messages": [HumanMessage(content=request.task)]},
        config={"recursion_limit": 10},
    )

    return {
        "status": "success",
        "model": QUANTUM_MODEL,
        "answer": result["messages"][-1].content,
        "tools_used": [
            m.name for m in result["messages"]
            if m.type == "tool"
        ],
    }
