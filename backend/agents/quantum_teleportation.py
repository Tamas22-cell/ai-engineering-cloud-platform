import numpy as np
from qiskit import QuantumCircuit
from qiskit.quantum_info import (
    Statevector,
    partial_trace,
    state_fidelity,
)


def run_teleportation(theta=1.2, phi=0.7):
    source = QuantumCircuit(1)
    source.ry(theta, 0)
    source.rz(phi, 0)

    target = Statevector.from_instruction(source)

    qc = QuantumCircuit(3)

    qc.ry(theta, 0)
    qc.rz(phi, 0)

    qc.h(1)
    qc.cx(1, 2)

    qc.cx(0, 1)
    qc.h(0)

    qc.cx(1, 2)
    qc.cz(0, 2)

    state = Statevector.from_instruction(qc)
    receiver = partial_trace(state, [0, 1])

    fidelity = float(state_fidelity(target, receiver))

    return {
        "algorithm": "Coherent Quantum Teleportation",
        "qubits": 3,
        "theta": theta,
        "phi": phi,
        "fidelity": fidelity,
        "success": fidelity >= 0.999,
        "depth": qc.depth(),
        "circuit": str(qc.draw(output="text")),
    }
