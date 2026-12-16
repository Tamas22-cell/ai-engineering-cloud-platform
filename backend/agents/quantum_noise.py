from qiskit import QuantumCircuit, transpile
from qiskit_aer import AerSimulator
from qiskit_aer.noise import NoiseModel, depolarizing_error


def run_noise_simulation(error_rate=0.05, shots=4096):
    if not 0 <= error_rate <= 0.3:
        raise ValueError("Invalid error rate")

    if not 1 <= shots <= 8192:
        raise ValueError("Invalid shots")

    qc = QuantumCircuit(2, 2)
    qc.h(0)
    qc.cx(0, 1)
    qc.measure([0, 1], [0, 1])

    noise = NoiseModel()

    noise.add_all_qubit_quantum_error(
        depolarizing_error(error_rate, 1), ["h"]
    )

    noise.add_all_qubit_quantum_error(
        depolarizing_error(error_rate, 2), ["cx"]
    )

    simulator = AerSimulator(noise_model=noise)
    compiled = transpile(qc, simulator, optimization_level=0)

    counts = simulator.run(
        compiled,
        shots=shots,
        seed_simulator=42,
    ).result().get_counts()

    errors = counts.get("01", 0) + counts.get("10", 0)

    return {
        "algorithm": "Quantum Noise Simulation",
        "noise_model": "Depolarizing",
        "qubits": 2,
        "shots": shots,
        "gate_error_parameter": error_rate,
        "counts": counts,
        "correlation_rate": 1 - errors / shots,
        "observed_error_rate": errors / shots,
        "ideal_correlation_rate": 1.0,
    }
