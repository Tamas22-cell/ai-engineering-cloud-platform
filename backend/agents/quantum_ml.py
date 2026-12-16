import numpy as np
from scipy.optimize import minimize
from qiskit import QuantumCircuit
from qiskit.quantum_info import Statevector, SparsePauliOp


def run_qml():
    x_train = np.array([0.1, 0.3, 0.6, 2.5, 2.8, 3.0])
    y_train = np.array([1, 1, 1, -1, -1, -1])

    observable = SparsePauliOp.from_list([("Z", 1.0)])

    def predict(x, params):
        qc = QuantumCircuit(1)
        qc.ry(x, 0)
        qc.rz(params[0], 0)
        qc.ry(params[1], 0)

        state = Statevector.from_instruction(qc)
        return float(state.expectation_value(observable).real)

    def loss(params):
        predictions = np.array([
            predict(x, params) for x in x_train
        ])
        return float(np.mean((predictions - y_train)**2))

    initial = [0.5, 0.5]

    result = minimize(
        loss,
        initial,
        method="COBYLA",
        options={"maxiter": 200},
    )

    x_test = np.array([0.2, 0.8, 2.3, 2.9])
    y_test = np.array([1, 1, -1, -1])

    predictions = np.array([
        1 if predict(x, result.x) >= 0 else -1
        for x in x_test
    ])

    return {
        "algorithm": "Variational Quantum Classifier",
        "data_source": "synthetic_demo",
        "qubits": 1,
        "training_samples": len(x_train),
        "test_samples": len(x_test),
        "initial_loss": loss(initial),
        "final_loss": float(result.fun),
        "test_accuracy": float(np.mean(predictions == y_test)),
        "parameters": result.x.tolist(),
        "predictions": predictions.tolist(),
    }
