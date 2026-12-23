"""Offline consistency checks for public benchmark reports, not provider attestation."""
import hashlib
import math

from core.benchmark_provenance import strict_json, validate_benchmark_snapshot

RAGAS_METRICS = ("faithfulness", "context_precision", "context_recall")


def unit_score(value):
    if type(value) not in (float, int) or not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError("Invalid benchmark score")
    return float(value)


def checked_average(reported, values, *, tolerance=1e-10):
    if not values:
        raise ValueError("Empty benchmark scores")
    actual = sum(values) / len(values)
    if not math.isclose(unit_score(reported), actual, rel_tol=0, abs_tol=tolerance):
        raise ValueError("Benchmark aggregate mismatch")
    return actual


def nonblank(value):
    return isinstance(value, str) and bool(value.strip())


def validate_report_pair(retrieval, ragas, rows_path, dataset_path):
    raw = rows_path.read_bytes()
    rows = strict_json(raw)
    provenance, dataset = validate_benchmark_snapshot(rows, dataset_path.read_bytes())
    passages = {p["id"]: p["text"] for p in dataset["passages"]}
    questions = {q["question"]: set(q["relevant_passage_ids"]) for q in dataset["queries"]}
    count = provenance["query_count"]
    digest = provenance["dataset_hash"]
    if not isinstance(retrieval, dict) or not isinstance(ragas, dict):
        raise ValueError("Invalid benchmark report")
    if retrieval.get("dataset_hash") != digest or ragas.get("dataset_hash") != digest:
        raise ValueError("Benchmark dataset mismatch")
    if ragas.get("input_hash") != hashlib.sha256(raw).hexdigest():
        raise ValueError("RAGAS input hash mismatch")
    if "status" in ragas and ragas["status"] != "COMPLETED":
        raise ValueError("RAGAS evaluation is not complete")
    if ragas.get("provenance_validated") is not True:
        raise ValueError("Missing benchmark provenance")
    for report, field in ((retrieval, "query_count"), (ragas, "query_count"), (ragas, "sample_count")):
        if type(report.get(field)) is not int or report[field] != count:
            raise ValueError("Benchmark sample count mismatch")
    k = retrieval.get("top_k")
    if type(k) is not int or not 1 <= k <= len(passages):
        raise ValueError("Invalid top-k")
    for report, fields in ((retrieval, ("embedding_model", "embedding_provider")),
                           (ragas, ("judge_model", "judge_provider", "engine_version"))):
        if not all(nonblank(report.get(field)) for field in fields):
            raise ValueError("Missing evaluator identity")
    if ragas.get("engine") != "ragas":
        raise ValueError("Unsupported evaluation engine")
    ranked_rows = retrieval.get("results")
    judged_rows = ragas.get("results")
    if not isinstance(ranked_rows, list) or not isinstance(judged_rows, list):
        raise ValueError("Missing per-query evidence")
    by_question = {row["user_input"]: row for row in rows}
    seen = set()
    recalls, ranks = [], []
    for row in ranked_rows:
        question = row["question"]
        if question not in questions or question in seen:
            raise ValueError("Duplicate or unknown retrieval question")
        seen.add(question)
        ids = row["retrieved_passage_ids"]
        relevant = questions[question]
        if (not isinstance(ids, list) or len(ids) != k
                or any(not isinstance(i, str) or i not in passages for i in ids)
                or len(set(ids)) != len(ids)
                or row.get("relevant_passage_ids") != sorted(relevant)):
            raise ValueError("Invalid retrieval ranking")
        if by_question[question]["retrieved_contexts"] != [passages[i] for i in ids]:
            raise ValueError("Retrieval and generation context mismatch")
        if not nonblank(by_question[question].get("response")):
            raise ValueError("Missing generated answer")
        recall = len(set(ids) & relevant) / len(relevant)
        rr = next((1 / rank for rank, i in enumerate(ids, 1) if i in relevant), 0.0)
        checked_average(row["recall_at_k"], [recall])
        checked_average(row["reciprocal_rank_at_k"], [rr])
        recalls.append(recall)
        ranks.append(rr)
    if seen != set(questions):
        raise ValueError("Incomplete retrieval evidence")
    seen.clear()
    scores = {name: [] for name in RAGAS_METRICS}
    for row in judged_rows:
        question = row["user_input"]
        if question not in questions or question in seen:
            raise ValueError("Duplicate or unknown RAGAS question")
        seen.add(question)
        for name in RAGAS_METRICS:
            scores[name].append(unit_score(row["metrics"][name]))
    if seen != set(questions):
        raise ValueError("Incomplete RAGAS evidence")
    metrics = {
        "recall_at_k": checked_average(retrieval["recall_at_k"], recalls, tolerance=0.000050000001),
        "mrr_at_k": checked_average(retrieval["mrr_at_k"], ranks, tolerance=0.000050000001),
        **{name: checked_average(ragas["metrics"][name], values) for name, values in scores.items()},
    }
    return {
        "dataset_hash": digest, "query_count": count,
        "embedding_model": retrieval["embedding_model"], "embedding_provider": retrieval["embedding_provider"],
        "judge_model": ragas["judge_model"], "judge_provider": ragas["judge_provider"],
        "judge_engine_version": ragas["engine_version"], "top_k": k, "metrics": metrics,
        "input_hash": ragas["input_hash"],
    }
