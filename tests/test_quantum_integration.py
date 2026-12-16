import pytest

from agents.quantum_simulator import simulate_bell
from agents.quantum_portfolio import optimize_portfolio
from agents.quantum_ml import run_qml
from agents.quantum_teleportation import run_teleportation
from agents.quantum_noise import run_noise_simulation


def test_bell_simulation():
    r = simulate_bell(1024)
    assert sum(r["counts"].values()) == 1024
    assert r["correlation_rate"] == 1.0


def test_invalid_shots():
    with pytest.raises(ValueError):
        simulate_bell(0)


def test_portfolio():
    r = optimize_portfolio()
    assert len(r["selected_assets"]) == 2
    assert abs(r["optimality_gap"]) < 1e-6


def test_quantum_ml():
    r = run_qml()
    assert r["test_accuracy"] >= 0.75
    assert r["final_loss"] < r["initial_loss"]


@pytest.mark.parametrize("theta,phi", [
    (0.0, 0.0),
    (1.2, 0.7),
    (2.5, 1.8),
])
def test_teleportation(theta, phi):
    assert run_teleportation(theta, phi)["fidelity"] >= 0.999


def test_noise():
    r = run_noise_simulation(0.05)
    assert 0 < r["observed_error_rate"] < 0.2
    assert sum(r["counts"].values()) == 4096


def test_zero_noise():
    assert run_noise_simulation(0)["correlation_rate"] == 1.0
