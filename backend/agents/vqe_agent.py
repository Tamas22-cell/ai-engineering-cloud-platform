from math import pi

import numpy as np
from scipy.optimize import minimize
from qiskit import QuantumCircuit
from qiskit.quantum_info import SparsePauliOp, Statevector

H = SparsePauliOp.from_list([
    ("ZZ", -1.0),
    ("XI", -0.5),
    ("IX", -0.5),
])


def ansatz(params):
    qc = QuantumCircuit(2)
    qc.ry(float(params[0]), 0)
    qc.ry(float(params[1]), 1)
    qc.cx(0, 1)
    qc.ry(float(params[2]), 0)
    qc.ry(float(params[3]), 1)
    return qc


def energy(params):
    state = Statevector.from_instruction(ansatz(params))
    return float(np.real(state.expectation_value(H)))


def run_vqe():
    best = None

    for seed in range(5):
        rng = np.random.default_rng(seed)
        initial = rng.uniform(-pi, pi, 4)

        result = minimize(
            energy,
            initial,
            method="COBYLA",
            options={"maxiter": 500, "tol": 1e-8},
        )

        params = np.asarray(result.x, dtype=float)
        if params.shape != (4,) or not np.isfinite(params).all() or not np.isfinite(result.fun):
            continue
        measured_energy = energy(params)
        if not np.isfinite(measured_energy):
            continue
        if best is None or measured_energy < best[0]:
            best = (measured_energy, params, bool(result.success))

    if best is None:
        raise RuntimeError("No valid VQE optimization result")
    estimate, params, converged = best
    exact = float(np.linalg.eigvalsh(H.to_matrix())[0])

    return {
        "status": "success",
        "algorithm": "VQE",
        "qubits": 2,
        "ground_state_energy": round(float(estimate), 6),
        "exact_energy": round(exact, 6),
        "absolute_error": round(abs(float(estimate) - exact), 6),
        "parameters": [round(float(x), 6) for x in params],
        "execution_mode": "statevector_simulation",
        "optimizer_converged": converged,
    }


if __name__ == "__main__":
    print(run_vqe())
