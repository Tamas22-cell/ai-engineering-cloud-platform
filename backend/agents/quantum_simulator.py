from qiskit import QuantumCircuit, transpile
from qiskit_aer import AerSimulator


def simulate_bell(shots: int = 1024):
    if not 1 <= shots <= 8192:
        raise ValueError("Shots must be between 1 and 8192")

    circuit = QuantumCircuit(2, 2)
    circuit.h(0)
    circuit.cx(0, 1)
    circuit.measure([0, 1], [0, 1])

    simulator = AerSimulator()
    compiled = transpile(circuit, simulator)

    counts = simulator.run(
        compiled,
        shots=shots,
    ).result().get_counts()

    return {
        "status": "success",
        "backend": "AerSimulator",
        "qubits": 2,
        "shots": shots,
        "depth": circuit.depth(),
        "counts": counts,
        "probabilities": {
            state: count / shots
            for state, count in counts.items()
        },
        "correlation_rate": (
            counts.get("00", 0) + counts.get("11", 0)
        ) / shots,
        "circuit": str(circuit.draw(output="text")),
    }
