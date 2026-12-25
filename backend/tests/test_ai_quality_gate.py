import json
import pytest

from core.ai_quality_gate import evaluate_quality_gate
from core.ai_regression import compare_quality
from core.benchmark_provenance import validate_benchmark_input


METRICS = {
    "recall_at_k": 0.90,
    "mrr_at_k": 0.85,
    "faithfulness": 0.95,
    "context_precision": 0.90,
    "context_recall": 0.90,
}


def benchmark():
    return {
        "dataset_hash": "test-dataset",
        "embedding_model": "test-embedding",
        "judge_model": "test-judge",
        "top_k": 3,
        "metrics": dict(METRICS),
    }


def test_quality_gate_pass():
    assert evaluate_quality_gate(METRICS)["passed"]


def test_quality_gate_failure():
    metrics = dict(METRICS)
    metrics["faithfulness"] = 0.40
    assert not evaluate_quality_gate(metrics)["passed"]


@pytest.mark.parametrize("value", [None, float("nan"), float("inf"), True, -1, 2])
def test_invalid_metric(value):
    metrics = dict(METRICS)
    metrics["faithfulness"] = value
    assert not evaluate_quality_gate(metrics)["passed"]


def test_missing_metric():
    metrics = dict(METRICS)
    del metrics["faithfulness"]
    assert not evaluate_quality_gate(metrics)["passed"]


def test_regression_pass():
    assert compare_quality(benchmark(), benchmark())["passed"]


def test_regression_failure():
    baseline = benchmark()
    candidate = benchmark()
    candidate["metrics"]["faithfulness"] = 0.80
    assert not compare_quality(baseline, candidate)["passed"]


def test_dataset_mismatch():
    baseline = benchmark()
    candidate = benchmark()
    candidate["dataset_hash"] = "different-dataset"

    with pytest.raises(ValueError):
        compare_quality(baseline, candidate)


@pytest.fixture
def dataset_path(tmp_path):
    p = tmp_path / "dataset.json"
    p.write_text(json.dumps({
        "dataset": "test-v1",
        "passages": [{"id": "p1", "text": "Reference"}],
        "queries": [{
            "question": "Question?",
            "relevant_passage_ids": ["p1"],
        }],
    }), encoding="utf-8")
    return p


def test_provenance_pass(dataset_path):
    rows = [{
        "user_input": "Question?",
        "reference": "Reference",
        "retrieved_contexts": ["Reference"],
    }]

    result = validate_benchmark_input(rows, dataset_path)
    assert result["provenance_validated"]
    assert len(result["dataset_hash"]) == 64


def test_provenance_invalid_reference(dataset_path):
    rows = [{
        "user_input": "Question?",
        "reference": "Fake reference",
        "retrieved_contexts": ["Reference"],
    }]

    with pytest.raises(ValueError):
        validate_benchmark_input(rows, dataset_path)


def test_provenance_incomplete_dataset(dataset_path):
    with pytest.raises(ValueError):
        validate_benchmark_input([], dataset_path)


@pytest.mark.parametrize("threshold", [True, False, None, "0.5", float("nan"), float("inf"), -0.1, 1.1])
def test_invalid_quality_threshold_rejected(threshold):
    with pytest.raises(ValueError, match="Invalid threshold"):
        evaluate_quality_gate(METRICS, {"faithfulness": threshold})


@pytest.mark.parametrize("threshold", [True, False, None, "0.05", float("nan"), float("inf"), -0.1, 1.1])
def test_invalid_regression_threshold_rejected(threshold):
    with pytest.raises(ValueError, match="Invalid regression threshold"):
        compare_quality(benchmark(), benchmark(), max_drop=threshold)


from core.quality_evidence import validate_report_pair
import hashlib


def report_fixture(tmp_path, dataset_path):
    rows = [{"user_input":"Question?", "response":"Answer", "reference":"Reference",
             "retrieved_contexts":["Reference"]}]
    path = tmp_path / "input.json"
    path.write_text(json.dumps(rows),encoding="utf-8")
    digest = hashlib.sha256(dataset_path.read_bytes()).hexdigest()
    retrieval = {"dataset_hash":digest,"query_count":1,"top_k":1,
                 "embedding_model":"test","embedding_provider":"fixture",
                 "recall_at_k":1.0,"mrr_at_k":1.0,
                 "results":[{"question":"Question?","relevant_passage_ids":["p1"],
                             "retrieved_passage_ids":["p1"],"recall_at_k":1.0,
                             "reciprocal_rank_at_k":1.0}]}
    scores={"faithfulness":0.9,"context_precision":0.9,"context_recall":0.9}
    ragas = {"dataset_hash":digest,"input_hash":hashlib.sha256(path.read_bytes()).hexdigest(),
             "query_count":1,"sample_count":1,"provenance_validated":True,"engine":"ragas",
             "engine_version":"fixture","judge_model":"test","judge_provider":"fixture",
             "metrics":dict(scores),"results":[{"user_input":"Question?","metrics":scores}]}
    return retrieval,ragas,path


def test_report_pair_recomputes_complete_scores(tmp_path,dataset_path):
    retrieval,ragas,path=report_fixture(tmp_path,dataset_path)
    candidate=validate_report_pair(retrieval,ragas,path,dataset_path)
    assert evaluate_quality_gate(candidate["metrics"])["passed"]
    assert candidate["query_count"]==1


@pytest.mark.parametrize("defect",["wrong_hash","input_hash","missing_row","duplicate_row","wrong_rank",
                                   "wrong_aggregate","wrong_judge_aggregate","wrong_count","wrong_top_k",
                                   "boolean_metric","missing_identity","unvalidated"])
def test_report_pair_rejects_inconsistent_evidence(tmp_path,dataset_path,defect):
    retrieval,ragas,path=report_fixture(tmp_path,dataset_path)
    if defect=="wrong_hash": retrieval["dataset_hash"]="a"*64
    elif defect=="input_hash": ragas["input_hash"]="a"*64
    elif defect=="missing_row": ragas["results"]=[]
    elif defect=="duplicate_row": retrieval["results"]*=2
    elif defect=="wrong_rank": retrieval["results"][0]["retrieved_passage_ids"]=["unknown"]
    elif defect=="wrong_aggregate": retrieval["recall_at_k"]=0.5
    elif defect=="wrong_judge_aggregate": ragas["metrics"]["faithfulness"]=1
    elif defect=="wrong_count": ragas["sample_count"]=2
    elif defect=="wrong_top_k": retrieval["top_k"]=True
    elif defect=="boolean_metric": ragas["results"][0]["metrics"]["faithfulness"]=True
    elif defect=="missing_identity": ragas["judge_model"]=""
    elif defect=="unvalidated": ragas["provenance_validated"]=False
    with pytest.raises(ValueError):
        validate_report_pair(retrieval,ragas,path,dataset_path)


def test_cli_replaces_stale_pass_on_invalid_evidence(tmp_path,dataset_path,monkeypatch):
    import run_quality_gate
    retrieval,ragas,path=report_fixture(tmp_path,dataset_path)
    r=tmp_path/"retrieval.json"
    j=tmp_path/"ragas.json"
    out=tmp_path/"gate.json"
    r.write_text(json.dumps(retrieval),encoding="utf-8")
    j.write_text(json.dumps(ragas),encoding="utf-8")
    monkeypatch.setattr(run_quality_gate,"DATASET_PATH",dataset_path)
    monkeypatch.setattr("sys.argv",["run_quality_gate","--retrieval",str(r),"--ragas",str(j),
                                   "--input",str(path),"--output",str(out)])
    assert run_quality_gate.main()==0
    report=json.loads(out.read_text())
    assert report["passed"] is True
    assert report["benchmark_review_ready"] is False
    assert report["production_promotion_authorized"] is False
    j.write_text("invalid",encoding="utf-8")
    assert run_quality_gate.main()==1
    assert json.loads(out.read_text())["status"]=="INVALID_EVIDENCE"


@pytest.mark.parametrize("defect", ["list", "null", "benchmark_list", "metrics_list",
                                    "duplicate_key", "nan", "wrong_evaluator",
                                    "malformed_retrieval", "invalid_drop"])
def test_cli_discards_stale_success_and_partial_evidence(tmp_path, dataset_path, monkeypatch, defect):
    import run_quality_gate
    retrieval, ragas, path = report_fixture(tmp_path, dataset_path)
    r = tmp_path / "retrieval.json"
    j = tmp_path / "ragas.json"
    out = tmp_path / "gate.json"
    base = tmp_path / "baseline.json"
    r.write_text(json.dumps(retrieval), encoding="utf-8")
    j.write_text(json.dumps(ragas), encoding="utf-8")
    monkeypatch.setattr(run_quality_gate, "DATASET_PATH", dataset_path)
    argv = ["run_quality_gate", "--retrieval", str(r), "--ragas", str(j),
            "--input", str(path), "--output", str(out)]
    monkeypatch.setattr("sys.argv", argv)
    assert run_quality_gate.main() == 0
    valid = json.loads(out.read_text())
    baseline = json.loads(out.read_text())
    if defect == "benchmark_list":
        baseline["benchmark"] = []
    elif defect == "metrics_list":
        baseline["benchmark"]["metrics"] = []
    elif defect == "wrong_evaluator":
        baseline["benchmark"]["judge_provider"] = "different"
    raw = json.dumps(baseline)
    if defect == "list":
        raw = "[]"
    elif defect == "null":
        raw = "null"
    elif defect == "duplicate_key":
        raw = raw[:-1] + ', "schema_version": 2}'
    elif defect == "nan":
        raw = raw[:-1] + ', "extra": NaN}'
    elif defect == "malformed_retrieval":
        r.write_text("[]", encoding="utf-8")
    base.write_text(raw, encoding="utf-8")
    argv += ["--baseline", str(base)]
    if defect == "invalid_drop":
        argv += ["--max-drop", "nan"]
    assert valid["passed"] is True
    assert run_quality_gate.main() == 1
    assert json.loads(out.read_text()) == run_quality_gate.invalid_report()
    assert not list(tmp_path.glob(".quality-gate-*.tmp"))


def test_atomic_output_does_not_overwrite_predictable_partial_file(tmp_path):
    from run_quality_gate import write_report
    output = tmp_path / "gate.json"
    protected = tmp_path / "gate.json.partial"
    protected.write_text("keep this", encoding="utf-8")
    write_report(output, {"passed": False})
    assert protected.read_text() == "keep this"
    assert json.loads(output.read_text()) == {"passed": False}
    assert not list(tmp_path.glob(".quality-gate-*.tmp"))


@pytest.mark.parametrize("defect", [
    "empty_identity", "passages_object", "blank_text", "duplicate_passage",
    "queries_object", "duplicate_question", "empty_relevant", "duplicate_relevant",
    "unknown_relevant", "invalid_top_k", "duplicate_key", "nonfinite_constant",
])
def test_provenance_rejects_malformed_dataset(dataset_path, defect):
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
    rows = [{"user_input": "Question?", "reference": "Reference",
             "retrieved_contexts": ["Reference"]}]
    if defect == "empty_identity":
        dataset["dataset"] = ""
    elif defect == "passages_object":
        dataset["passages"] = {}
    elif defect == "blank_text":
        dataset["passages"][0]["text"] = " "
    elif defect == "duplicate_passage":
        dataset["passages"] *= 2
    elif defect == "queries_object":
        dataset["queries"] = {}
    elif defect == "duplicate_question":
        dataset["queries"] *= 2
    elif defect == "empty_relevant":
        dataset["queries"][0]["relevant_passage_ids"] = []
    elif defect == "duplicate_relevant":
        dataset["queries"][0]["relevant_passage_ids"] = ["p1", "p1"]
    elif defect == "unknown_relevant":
        dataset["queries"][0]["relevant_passage_ids"] = ["unknown"]
    elif defect == "invalid_top_k":
        dataset["top_k"] = True
    raw = json.dumps(dataset)
    if defect == "duplicate_key":
        raw = raw[:-1] + ', "dataset": "test-v1"}'
    elif defect == "nonfinite_constant":
        raw = raw[:-1] + ', "extra": NaN}'
    dataset_path.write_text(raw, encoding="utf-8")
    with pytest.raises(ValueError):
        validate_benchmark_input(rows, dataset_path)


def test_quality_evidence_uses_single_dataset_snapshot(tmp_path, dataset_path):
    retrieval, ragas, path = report_fixture(tmp_path, dataset_path)
    original = dataset_path.read_bytes()

    class SnapshotSource:
        reads = 0

        def read_bytes(self):
            self.reads += 1
            if self.reads != 1:
                raise AssertionError("Dataset must not be read twice")
            return original

    source = SnapshotSource()
    candidate = validate_report_pair(retrieval, ragas, path, source)
    assert source.reads == 1
    assert candidate["dataset_hash"] == hashlib.sha256(original).hexdigest()


@pytest.mark.parametrize("status", ["FAILED", "IN_PROGRESS", None])
def test_quality_evidence_rejects_unfinished_ragas(tmp_path, dataset_path, status):
    retrieval, ragas, path = report_fixture(tmp_path, dataset_path)
    ragas["status"] = status
    with pytest.raises(ValueError, match="not complete"):
        validate_report_pair(retrieval, ragas, path, dataset_path)


def test_quality_evidence_rejects_ambiguous_input_json(tmp_path, dataset_path):
    retrieval, ragas, path = report_fixture(tmp_path, dataset_path)
    raw = path.read_text(encoding="utf-8").replace('"response": "Answer"', '"response": "Other", "response": "Answer"')
    path.write_text(raw, encoding="utf-8")
    ragas["input_hash"] = hashlib.sha256(path.read_bytes()).hexdigest()
    with pytest.raises(ValueError, match="Duplicate JSON key"):
        validate_report_pair(retrieval, ragas, path, dataset_path)


@pytest.mark.parametrize("value", [10**400, -(10**400)])
def test_extreme_quality_numbers_fail_closed(value):
    from core.quality_evidence import unit_score
    metrics = dict(METRICS, faithfulness=value)
    report = evaluate_quality_gate(metrics)
    assert report["passed"] is False
    assert "faithfulness" in report["failed_metrics"]
    json.dumps(report, allow_nan=False)
    with pytest.raises(ValueError, match="Invalid threshold"):
        evaluate_quality_gate(METRICS, {"faithfulness": value})
    with pytest.raises(ValueError, match="Invalid benchmark score"):
        unit_score(value)
    with pytest.raises(ValueError, match="Invalid regression threshold"):
        compare_quality(benchmark(), benchmark(), max_drop=value)
    candidate = benchmark()
    candidate["metrics"]["faithfulness"] = value
    with pytest.raises(ValueError, match="Invalid metric"):
        compare_quality(benchmark(), candidate)


@pytest.mark.parametrize("field,value", [
    ("dataset_hash", ""), ("embedding_model", " "), ("judge_model", 123),
    ("top_k", True), ("top_k", 0), ("top_k", 3.0),
])
def test_regression_rejects_matching_but_invalid_metadata(field, value):
    baseline, candidate = benchmark(), benchmark()
    baseline[field] = candidate[field] = value
    with pytest.raises(ValueError, match="Incompatible benchmark"):
        compare_quality(baseline, candidate)


@pytest.mark.parametrize("value", [None, [], "metrics"])
def test_regression_rejects_malformed_metrics(value):
    candidate = benchmark()
    candidate["metrics"] = value
    with pytest.raises(ValueError, match="Invalid benchmark report"):
        compare_quality(benchmark(), candidate)
