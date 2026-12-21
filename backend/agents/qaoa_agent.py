from itertools import product
import numpy as np

from qiskit import QuantumCircuit
from qiskit.quantum_info import Statevector
from scipy.optimize import minimize

EDGES = [(0, 1), (1, 2), (0, 2)]
N = 3


def cut_value(bits):
    return sum(bits[i] != bits[j] for i, j in EDGES)


def classical_max_cut():
    """Find the exact Max-Cut optimum by exhaustive search for this small graph."""
    candidates = (
        (cut_value(bits), "".join(map(str, bits[::-1])), bits)
        for bits in product((0, 1), repeat=N)
    )
    value, bitstring, _ = max(candidates, key=lambda candidate: candidate[0])
    return {
        "algorithm": "classical_exhaustive_search",
        "best_bitstring": bitstring,
        "cut_value": value,
        "bitstring_order": "q2_q1_q0",
    }


def build_qaoa(gamma, beta):
    qc = QuantumCircuit(N)
    qc.h(range(N))

    for i, j in EDGES:
        qc.rzz(2 * gamma, i, j)

    for i in range(N):
        qc.rx(2 * beta, i)

    return qc


def probabilities(params):
    qc = build_qaoa(*params)
    return Statevector.from_instruction(qc).probabilities_dict()


def objective(params):
    return -sum(
        probability * cut_value([int(x) for x in bitstring[::-1]])
        for bitstring, probability in probabilities(params).items()
    )


def run_qaoa():
    best = None

    for gamma in [0.2, 0.6, 1.0]:
        for beta in [0.2, 0.6, 1.0]:
            result = minimize(
                objective,
                [gamma, beta],
                method="COBYLA",
                options={"maxiter": 150},
            )
            params = np.asarray(result.x, dtype=float)
            if params.shape != (2,) or not np.isfinite(params).all() or not np.isfinite(result.fun):
                continue
            candidate = probabilities(params)
            values = np.asarray(list(candidate.values()), dtype=float)
            if not candidate or not np.isfinite(values).all() or np.any(values < 0) or not np.isclose(values.sum(), 1.0, atol=1e-8, rtol=0):
                continue
            expected = sum(prob * cut_value([int(x) for x in bits[::-1]])
                           for bits, prob in candidate.items())
            if best is None or expected > best[0]:
                best = (expected, params, candidate, bool(result.success))

    if best is None:
        raise RuntimeError("No valid QAOA optimization result")
    expectation, params, probs, converged = best
    top = max(probs, key=probs.get)
    bits = [int(x) for x in top[::-1]]
    observed_cut = cut_value(bits)
    expected_cut = round(float(expectation), 6)
    baseline = classical_max_cut()
    optimal_probability = sum(prob for bits, prob in probs.items()
                              if cut_value([int(x) for x in bits[::-1]]) == baseline["cut_value"])

    return {
        "status": "success",
        "algorithm": "QAOA",
        "problem": "Max-Cut",
        "qubits": N,
        "best_bitstring": top,
        "cut_value": observed_cut,
        "expected_cut": expected_cut,
        "parameters": [round(float(x), 6) for x in params],
        "execution_mode": "statevector_simulation",
        "bitstring_order": "q2_q1_q0",
        "selection_method": "most_probable_state",
        "optimizer_converged": converged,
        "optimal_state_probability": float(optimal_probability),
        "classical_baseline": baseline,
        "sample_gap_to_classical": baseline["cut_value"] - observed_cut,
        "expected_gap_to_classical": round(
            baseline["cut_value"] - expected_cut, 6
        ),
    }


if __name__ == "__main__":
    print(run_qaoa())
