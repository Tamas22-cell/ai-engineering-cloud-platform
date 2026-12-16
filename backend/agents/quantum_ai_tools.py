from langchain_core.tools import tool

from agents.quantum_simulator import simulate_bell
from agents.quantum_portfolio import optimize_portfolio
from agents.quantum_ml import run_qml
from agents.quantum_teleportation import run_teleportation
from agents.quantum_noise import run_noise_simulation


@tool
def quantum_simulate(shots: int = 1024) -> dict:
    """Simulate and measure an entangled Bell state."""
    return simulate_bell(shots)


@tool
def quantum_portfolio_optimize() -> dict:
    """Optimize a synthetic portfolio using QAOA."""
    return optimize_portfolio()


@tool
def quantum_machine_learning() -> dict:
    """Train and evaluate a variational quantum classifier."""
    return run_qml()


@tool
def quantum_teleport() -> dict:
    """Simulate coherent quantum state teleportation."""
    return run_teleportation()


@tool
def quantum_noise_analyze(error_rate: float = 0.05) -> dict:
    """Analyze depolarizing quantum gate noise."""
    return run_noise_simulation(error_rate)


quantum_ai_tools = [
    quantum_simulate,
    quantum_portfolio_optimize,
    quantum_machine_learning,
    quantum_teleport,
    quantum_noise_analyze,
]
