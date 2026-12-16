import numpy as np
from itertools import product
from scipy.optimize import minimize
from qiskit import QuantumCircuit
from qiskit.circuit.library import DiagonalGate
from qiskit.quantum_info import Statevector


def optimize_portfolio():
    assets = ["BTC", "ETH", "NVDA", "IONQ"]
    returns = np.array([0.18, 0.15, 0.16, 0.22])

    covariance = np.array([
        [0.12, 0.07, 0.03, 0.04],
        [0.07, 0.10, 0.02, 0.03],
        [0.03, 0.02, 0.08, 0.04],
        [0.04, 0.03, 0.04, 0.18],
    ])

    n = len(assets)
    budget = 2
    risk = 0.5
    penalty = 2.0

    states = np.array(list(product([0, 1], repeat=n)))
    costs = np.array([
        risk * (x @ covariance @ x)
        - returns @ x
        + penalty * (sum(x) - budget)**2
        for x in states
    ])

    def probabilities(params):
        gamma, beta = params
        qc = QuantumCircuit(n)
        qc.h(range(n))
        qc.append(DiagonalGate(np.exp(-1j * gamma * costs)), list(range(n)))
        qc.rx(2 * beta, range(n))
        return Statevector.from_instruction(qc).probabilities()

    result = minimize(
        lambda p: float(probabilities(p) @ costs),
        [0.8, 0.4],
        method="COBYLA",
        options={"maxiter": 200},
    )

    probs = probabilities(result.x)
    feasible = [i for i, x in enumerate(states) if sum(x) == budget]
    best = max(feasible, key=lambda i: probs[i])
    baseline = min(feasible, key=lambda i: costs[i])
    selected = states[best]

    return {
        "algorithm": "QAOA",
        "data_source": "synthetic_demo",
        "qubits": n,
        "selected_assets": [
            a for a, x in zip(assets, selected) if x
        ],
        "expected_return": float(returns @ selected / budget),
        "portfolio_variance": float(
            selected @ covariance @ selected / budget**2
        ),
        "selection_probability": float(probs[best]),
        "feasible_probability": float(sum(probs[i] for i in feasible)),
        "classical_optimum": [
            a for a, x in zip(assets, states[baseline]) if x
        ],
        "optimality_gap": float(costs[best] - costs[baseline]),
    }

