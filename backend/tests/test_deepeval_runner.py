from types import SimpleNamespace
import pytest
from evaluate_deepeval import score_rows

class Metric:
    def measure(self, case):
        self.score = 0.25
        self.reason = "mock"

def test_aggregation():
    row = dict(user_input="q", response="a", reference="r", retrieved_contexts=["c"])
    report = score_rows([row, dict(row, user_input="q2")], lambda x: x, lambda: {"hallucination": Metric()})
    assert report["sample_count"] == 2
    assert report["metrics"] == {"hallucination": 0.25}

def test_reject_empty():
    with pytest.raises(ValueError):
        score_rows([], None, None)


def sample_row(question="q"):
    return dict(user_input=question, response="a", reference="r", retrieved_contexts=["c"])


class FixedMetric:
    def __init__(self, value):
        self.score = value
        self.reason = "synthetic"
    def measure(self, case):
        pass


@pytest.mark.parametrize("value", [True, False, "0.75", None, float("nan"), float("inf"), -0.01, 1.01])
def test_invalid_score(value):
    with pytest.raises(ValueError, match="Invalid score"):
        score_rows([sample_row()], lambda x: x, lambda: {"faithfulness": FixedMetric(value)})


@pytest.mark.parametrize("invalid", [None, {"user_input": "q2"}, dict(sample_row("q2"), retrieved_contexts=[]), sample_row()])
def test_validate_all_rows_before_judge(invalid):
    calls = []
    with pytest.raises(ValueError):
        score_rows([sample_row(), invalid], lambda x: calls.append(x), lambda: calls.append("metrics"))
    assert calls == []


def test_reject_empty_metrics():
    with pytest.raises(ValueError, match="Missing evaluation metrics"):
        score_rows([sample_row()], lambda x: x, lambda: {})


def test_reject_inconsistent_metric_sets():
    sets = iter([{"faithfulness": FixedMetric(1)}, {"hallucination": FixedMetric(0)}])
    with pytest.raises(ValueError, match="Inconsistent"):
        score_rows([sample_row(), sample_row("q2")], lambda x: x, lambda: next(sets))


def test_aggregate_distinct_scores_and_preserve_raw_hallucination():
    scores = iter([0.0, 1.0])
    result = score_rows([sample_row(), sample_row("q2")], lambda x: x,
                        lambda: {"hallucination": FixedMetric(next(scores))})
    assert result["metrics"] == {"hallucination": 0.5}
    assert [row["metrics"]["hallucination"] for row in result["results"]] == [0.0, 1.0]


import hashlib
import json
import evaluate_deepeval


@pytest.fixture
def cli_files(tmp_path, monkeypatch):
    source = tmp_path / "input.json"
    source.write_text(json.dumps([sample_row()]), encoding="utf-8")
    output = tmp_path / "report.json"
    output.write_text(json.dumps({"status": "COMPLETED", "old": True}), encoding="utf-8")
    argv = ["evaluate_deepeval", str(source), "--output", str(output)]
    monkeypatch.setattr("sys.argv", argv)
    return source, output, argv


def test_cli_hashes_original_snapshot(cli_files, monkeypatch):
    source, output, _ = cli_files
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    def judge(rows, model):
        assert json.loads(output.read_text()) == {"status": "IN_PROGRESS"}
        source.write_text("[]", encoding="utf-8")
        return {"engine_version": "fixture", "metrics": {}, "results": [], "sample_count": len(rows)}
    monkeypatch.setattr(evaluate_deepeval, "evaluate_with_local_judge", judge)
    assert evaluate_deepeval.main() == 0
    report = json.loads(output.read_text())
    assert report["status"] == "COMPLETED"
    assert report["input_hash"] == digest
    assert report["provider_attested"] is False


def test_cli_failure_replaces_stale_report(cli_files, monkeypatch, capsys):
    _, output, _ = cli_files
    def fail(*args):
        raise RuntimeError("private fixture response")
    monkeypatch.setattr(evaluate_deepeval, "evaluate_with_local_judge", fail)
    assert evaluate_deepeval.main() == 1
    assert json.loads(output.read_text()) == {"status": "FAILED"}
    assert "private fixture response" not in capsys.readouterr().out


@pytest.mark.parametrize("invalid", ["[]", '[{"user_input":"a","user_input":"b"}]', "NaN"])
def test_cli_invalid_input_never_calls_judge(cli_files, monkeypatch, invalid):
    source, output, _ = cli_files
    source.write_text(invalid, encoding="utf-8")
    calls = []
    monkeypatch.setattr(evaluate_deepeval, "evaluate_with_local_judge", lambda *args: calls.append(args))
    assert evaluate_deepeval.main() == 1
    assert not calls
    assert json.loads(output.read_text()) == {"status": "FAILED"}


def test_cli_protects_input(cli_files):
    source, _, argv = cli_files
    original = source.read_bytes()
    argv[-1] = str(source)
    with pytest.raises(SystemExit):
        evaluate_deepeval.main()
    assert source.read_bytes() == original
