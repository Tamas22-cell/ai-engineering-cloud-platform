from types import SimpleNamespace
import pytest
from evaluate_deepeval import score_rows

class Metric:
    def measure(self, case):
        self.score = 0.25
        self.reason = "mock"

def test_aggregation():
    row = dict(user_input="q", response="a", reference="r", retrieved_contexts=["c"])
    report = score_rows([row, row], lambda x: x, lambda: {"hallucination": Metric()})
    assert report["sample_count"] == 2
    assert report["metrics"] == {"hallucination": 0.25}

def test_reject_empty():
    with pytest.raises(ValueError):
        score_rows([], None, None)
