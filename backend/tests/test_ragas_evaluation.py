import asyncio
from types import SimpleNamespace
import pytest
from evaluate_ragas import score_rows

class Judge:
    async def ascore(self, **kwargs):
        return SimpleNamespace(value=0.75)

def test_scores():
    row = dict(user_input="question", response="answer", retrieved_contexts=["context"], reference="reference")
    result = asyncio.run(score_rows([row], {"faithfulness": (Judge(), ("response",))}))
    assert result["sample_count"] == 1
    assert result["metrics"] == {"faithfulness": 0.75}

def test_empty():
    with pytest.raises(ValueError):
        asyncio.run(score_rows([], {}))


import hashlib
import json
import evaluate_ragas


def sample_row(question="question"):
    return dict(user_input=question, response="answer",
                retrieved_contexts=["context"], reference="context")


class CountingJudge:
    def __init__(self, value=0.75):
        self.value = value
        self.calls = 0

    async def ascore(self, **kwargs):
        self.calls += 1
        return SimpleNamespace(value=self.value)


@pytest.mark.parametrize("value", [True, False, "0.75", None, float("nan"), float("inf"), -0.01, 1.01])
def test_invalid_judge_scores(value):
    with pytest.raises(ValueError):
        asyncio.run(score_rows([sample_row()], {"faithfulness": (CountingJudge(value), ("response",))}))


def test_reject_all_rows_before_judging():
    judge = CountingJudge()
    invalid = sample_row("second")
    invalid["response"] = ""
    with pytest.raises(ValueError):
        asyncio.run(score_rows([sample_row(), invalid], {"faithfulness": (judge, ("response",))}))
    assert judge.calls == 0


def test_reject_duplicate_questions_before_judging():
    judge = CountingJudge()
    with pytest.raises(ValueError):
        asyncio.run(score_rows([sample_row(), sample_row()], {"faithfulness": (judge, ("response",))}))
    assert judge.calls == 0


def test_reject_empty_scorers():
    with pytest.raises(ValueError):
        asyncio.run(score_rows([sample_row()], {}))


@pytest.fixture
def cli_files(tmp_path, monkeypatch):
    dataset = tmp_path / "dataset.json"
    dataset.write_text(json.dumps({
        "dataset": "fixture",
        "passages": [{"id": "p1", "text": "context"}],
        "queries": [{"question": "question", "relevant_passage_ids": ["p1"]}],
    }), encoding="utf-8")
    input_path = tmp_path / "input.json"
    input_path.write_text(json.dumps([sample_row()]), encoding="utf-8")
    output = tmp_path / "report.json"
    output.write_text(json.dumps({"old": "success", "provenance_validated": True}), encoding="utf-8")
    monkeypatch.setattr(evaluate_ragas, "DATASET_PATH", dataset)
    argv = ["evaluate_ragas", str(input_path), "--model", "test",
            "--provider", "ollama", "--output", str(output)]
    monkeypatch.setattr("sys.argv", argv)
    return input_path, output, argv


def test_report_hash_uses_original_input_snapshot(cli_files, monkeypatch):
    input_path, output, _ = cli_files
    original_hash = hashlib.sha256(input_path.read_bytes()).hexdigest()

    async def mock_provider(rows, model, provider):
        assert json.loads(output.read_text())["status"] == "IN_PROGRESS"
        assert rows[0]["response"] == "answer"
        input_path.write_text(json.dumps([dict(sample_row(), response="changed")]), encoding="utf-8")
        return {"engine_version": "fixture", "sample_count": 1, "metrics": {}, "results": []}

    monkeypatch.setattr(evaluate_ragas, "evaluate_with_provider", mock_provider)
    assert asyncio.run(evaluate_ragas.main()) == 0
    report = json.loads(output.read_text())
    assert report["status"] == "COMPLETED"
    assert report["input_hash"] == original_hash
    assert report["input_hash"] != hashlib.sha256(input_path.read_bytes()).hexdigest()


def test_failed_provider_replaces_previous_report(cli_files, monkeypatch, capsys):
    _, output, _ = cli_files

    async def fail(*args):
        raise RuntimeError("sensitive provider response")

    monkeypatch.setattr(evaluate_ragas, "evaluate_with_provider", fail)
    assert asyncio.run(evaluate_ragas.main()) == 1
    assert json.loads(output.read_text()) == {"status": "FAILED", "provenance_validated": False}
    assert "sensitive provider response" not in capsys.readouterr().out


def test_invalid_input_rejected_without_provider(cli_files, monkeypatch):
    input_path, output, _ = cli_files
    input_path.write_text("[]", encoding="utf-8")
    calls = []

    async def mock_provider(*args):
        calls.append(args)

    monkeypatch.setattr(evaluate_ragas, "evaluate_with_provider", mock_provider)
    assert asyncio.run(evaluate_ragas.main()) == 1
    assert not calls
    assert json.loads(output.read_text())["status"] == "FAILED"


def test_output_cannot_overwrite_input(cli_files):
    input_path, _, argv = cli_files
    original = input_path.read_bytes()
    argv[-1] = str(input_path)
    with pytest.raises(SystemExit):
        asyncio.run(evaluate_ragas.main())
    assert input_path.read_bytes() == original


def test_aggregate_distinct_rows_and_metrics():
    class SequenceJudge:
        def __init__(self, values):
            self.values = iter(values)

        async def ascore(self, **kwargs):
            return SimpleNamespace(value=next(self.values))

    report = asyncio.run(score_rows(
        [sample_row("first"), sample_row("second")],
        {"faithfulness": (SequenceJudge([0.0, 1.0]), ("response",)),
         "context_precision": (SequenceJudge([0.25, 0.75]), ("retrieved_contexts",))},
    ))
    assert report["sample_count"] == 2
    assert report["metrics"] == {"faithfulness": 0.5, "context_precision": 0.5}
    assert [row["user_input"] for row in report["results"]] == ["first", "second"]
    assert report["results"][0]["metrics"]["faithfulness"] == 0.0
    assert report["results"][1]["metrics"]["faithfulness"] == 1.0


def test_judge_exception_does_not_return_partial_report():
    class FailingJudge:
        async def ascore(self, **kwargs):
            raise RuntimeError("synthetic failure")

    with pytest.raises(RuntimeError, match="synthetic failure"):
        asyncio.run(score_rows([sample_row()], {
            "faithfulness": (CountingJudge(), ("response",)),
            "context_precision": (FailingJudge(), ("retrieved_contexts",)),
        }))


def test_resume_skips_completed_rows_and_keeps_aggregate():
    rows = [sample_row("first"), sample_row("second")]
    judge = CountingJudge(0.75)
    saved = [{"user_input": "first", "metrics": {"faithfulness": 0.25}}]
    progress = []
    report = asyncio.run(score_rows(rows, {"faithfulness": (judge, ("response",))},
                                    saved=saved, on_row=lambda r: progress.append(len(r))))
    assert judge.calls == 1
    assert progress == [2]
    assert report["sample_count"] == 2
    assert report["metrics"] == {"faithfulness": 0.5}


@pytest.mark.parametrize("saved", [
    [{"user_input": "wrong", "metrics": {"faithfulness": 0.5}}],
    [{"user_input": "first", "metrics": {"other": 0.5}}],
    [{"user_input": "first", "metrics": {"faithfulness": True}}],
    [{"user_input": "first", "metrics": {"faithfulness": 1.5}}],
    [{"user_input": "first", "metrics": {"faithfulness": float("nan")}}],
    [{"user_input": "first", "metrics": {"faithfulness": 0.5}}] * 2,
])
def test_bad_checkpoint_is_rejected_before_judge_calls(saved):
    judge = CountingJudge()
    with pytest.raises(ValueError):
        asyncio.run(score_rows([sample_row("first")],
                               {"faithfulness": (judge, ("response",))}, saved=saved))
    assert judge.calls == 0


def test_progress_only_after_complete_row():
    class FailingJudge:
        async def ascore(self, **kwargs):
            raise RuntimeError("fixture")

    progress = []
    with pytest.raises(RuntimeError):
        asyncio.run(score_rows([sample_row()], {
            "faithfulness": (CountingJudge(), ("response",)),
            "context_precision": (FailingJudge(), ("response",)),
        }, on_row=lambda r: progress.append(len(r))))
    assert progress == []


def test_checkpoint_cannot_overwrite_input(cli_files):
    input_path, _, argv = cli_files
    original = input_path.read_bytes()
    argv.extend(["--checkpoint", str(input_path)])
    with pytest.raises(SystemExit):
        asyncio.run(evaluate_ragas.main())
    assert input_path.read_bytes() == original
