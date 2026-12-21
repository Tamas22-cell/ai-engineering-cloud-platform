"""Integration smoke tests for real Qiskit QAOA and VQE execution.

Run with: PYTHONPATH=backend pytest -q tests/test_quantum_algorithms.py
"""
import pytest
from types import SimpleNamespace
from agents import qaoa_agent, vqe_agent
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
    assert result["execution_mode"] == "statevector_simulation"
    assert result["selection_method"] == "most_probable_state"
    assert 0 <= result["optimal_state_probability"] <= 1.000001
    assert isinstance(result["optimizer_converged"], bool)
    assert result["bitstring_order"] == result["classical_baseline"]["bitstring_order"]


def test_vqe_energy_matches_exact_diagonalization():
    result = run_vqe()
    assert result["status"] == "success"
    assert result["algorithm"] == "VQE"
    assert result["qubits"] == 2
    assert result["ground_state_energy"] >= result["exact_energy"] - 0.00001
    assert result["absolute_error"] < 0.05
    assert len(result["parameters"]) == 4
    assert result["execution_mode"] == "statevector_simulation"
    assert isinstance(result["optimizer_converged"], bool)


def test_classical_reference_uses_qiskit_bit_order(monkeypatch):
    # Asymmetric graph: triangle symmetry previously hid the ordering mismatch.
    monkeypatch.setattr(qaoa_agent, "EDGES", [(0, 1)])
    reference = qaoa_agent.classical_max_cut()
    decoded = [int(bit) for bit in reference["best_bitstring"][::-1]]
    assert qaoa_agent.cut_value(decoded) == reference["cut_value"] == 1


@pytest.mark.parametrize("module,run,size", [(qaoa_agent, run_qaoa, 2), (vqe_agent, run_vqe, 4)])
def test_invalid_optimizer_results_are_not_reported_as_success(monkeypatch, module, run, size):
    monkeypatch.setattr(module, "minimize", lambda *args, **kwargs: SimpleNamespace(
        x=[float("nan")] * size, fun=float("nan"), success=False))
    with pytest.raises(RuntimeError, match="No valid"):
        run()


def test_qaoa_uses_distribution_not_unverified_optimizer_objective(monkeypatch):
    monkeypatch.setattr(qaoa_agent, "minimize", lambda *args, **kwargs: SimpleNamespace(
        x=[0.1, 0.2], fun=-100.0, success=False))
    monkeypatch.setattr(qaoa_agent, "probabilities", lambda params: {"000": 0.25, "001": 0.75})
    result = run_qaoa()
    assert result["expected_cut"] == 1.5
    assert result["optimal_state_probability"] == 0.75
    assert result["optimizer_converged"] is False


def test_vqe_recomputes_candidate_energy(monkeypatch):
    monkeypatch.setattr(vqe_agent, "minimize", lambda *args, **kwargs: SimpleNamespace(
        x=[0.0] * 4, fun=-100.0, success=False))
    result = run_vqe()
    assert result["ground_state_energy"] == round(vqe_agent.energy([0.0] * 4), 6)
    assert result["optimizer_converged"] is False
