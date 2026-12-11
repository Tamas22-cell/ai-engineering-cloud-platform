"""Held-out evaluation input and scoring tests; no GPU required."""
import pytest

from gpu_worker.evaluate_adapter import exact_match, load_heldout


def test_exact_match():
    assert exact_match(["yes", " no "], ["yes", "no"]) == 1.0
    assert exact_match(["yes", "no"], ["yes", "YES"]) == 0.5


@pytest.mark.parametrize("predictions,references", [([], []), (["a"], []), ([], ["a"])])
def test_exact_match_rejects_bad_inputs(predictions, references):
    with pytest.raises(ValueError):
        exact_match(predictions, references)


def test_load_heldout(tmp_path):
    path = tmp_path / "eval.jsonl"
    path.write_text('{"prompt":"Q1","reference":"A1"}\n{"prompt":"Q2","reference":"A2"}\n', encoding="utf-8")
    assert len(load_heldout(path)) == 2


def test_load_heldout_rejects_missing_reference(tmp_path):
    path = tmp_path / "eval.jsonl"
    path.write_text('{"prompt":"Q1"}\n', encoding="utf-8")
    with pytest.raises(ValueError, match="line 1"):
        load_heldout(path)
