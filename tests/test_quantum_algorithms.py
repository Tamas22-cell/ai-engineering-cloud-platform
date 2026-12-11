"""Integration smoke tests for real Qiskit QAOA and VQE execution.

Run with: PYTHONPATH=backend pytest -q tests/test_quantum_algorithms.py
"""
from agents.qaoa_agent import run_qaoa
from agents.vqe_agent import run_vqe


def test_qaoa_max_cut_matches_known_triangle_bounds():
    result = run_qaoa()
    assert result["status"] == "success"
    assert result["algorithm"] == "QAOA"
    assert result["qubits"] == 3
    assert result["classical_baseline"]["cut_value"] == 2
    assert 0 <= result["cut_value"] <= 2
    assert 0 <= result["expected_cut"] <= 2.000001
    assert len(result["parameters"]) == 2


def test_vqe_energy_matches_exact_diagonalization():
    result = run_vqe()
    assert result["status"] == "success"
    assert result["algorithm"] == "VQE"
    assert result["qubits"] == 2
    assert result["ground_state_energy"] >= result["exact_energy"] - 0.00001
    assert result["absolute_error"] < 0.05
    assert len(result["parameters"]) == 4
