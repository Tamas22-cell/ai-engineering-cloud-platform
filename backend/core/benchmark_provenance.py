"""Validate public benchmark provenance against one immutable byte snapshot."""
import hashlib
import json
from pathlib import Path


def strict_json(raw):
    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate JSON key")
            result[key] = value
        return result

    def reject_constant(_value):
        raise ValueError("Nonfinite JSON constant")

    return json.loads(raw, object_pairs_hook=unique_object, parse_constant=reject_constant)


def nonblank(value):
    return isinstance(value, str) and bool(value.strip())


def validate_benchmark_snapshot(rows, dataset_bytes):
    dataset = strict_json(dataset_bytes)
    if not isinstance(dataset, dict) or not nonblank(dataset.get("dataset")):
        raise ValueError("Invalid benchmark dataset identity")
    passage_rows, query_rows = dataset.get("passages"), dataset.get("queries")
    if not isinstance(passage_rows, list) or not passage_rows:
        raise ValueError("Missing benchmark passages")
    if not isinstance(query_rows, list) or not query_rows:
        raise ValueError("Missing benchmark queries")
    passages = {}
    for passage in passage_rows:
        if not isinstance(passage, dict) or not nonblank(passage.get("id")) or not nonblank(passage.get("text")):
            raise ValueError("Invalid benchmark passage")
        identifier = passage["id"]
        if identifier in passages:
            raise ValueError("Duplicate passage IDs")
        passages[identifier] = passage["text"]
    if "top_k" in dataset and (type(dataset["top_k"]) is not int or not 1 <= dataset["top_k"] <= len(passages)):
        raise ValueError("Invalid dataset top-k")

    expected = {}
    for query in query_rows:
        if not isinstance(query, dict) or not nonblank(query.get("question")):
            raise ValueError("Invalid benchmark question")
        question = query["question"]
        if question in expected:
            raise ValueError("Duplicate dataset questions")
        ids = query.get("relevant_passage_ids")
        if (not isinstance(ids, list) or not ids or
                any(not nonblank(i) or i not in passages for i in ids) or
                len(set(ids)) != len(ids)):
            raise ValueError("Invalid relevant passage IDs")
        expected[question] = " ".join(passages[i] for i in sorted(ids))

    if not isinstance(rows, list) or len(rows) != len(expected):
        raise ValueError("Incomplete benchmark dataset")
    seen = set()
    allowed_contexts = set(passages.values())
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Invalid benchmark row")
        question = row.get("user_input")
        if not nonblank(question) or question not in expected:
            raise ValueError("Unknown benchmark question")
        if question in seen:
            raise ValueError("Duplicate benchmark question")
        if row.get("reference") != expected[question]:
            raise ValueError("Reference mismatch")
        contexts = row.get("retrieved_contexts")
        if (not isinstance(contexts, list) or not contexts or
                any(not nonblank(context) or context not in allowed_contexts for context in contexts)):
            raise ValueError("Invalid retrieval context")
        seen.add(question)
    if seen != set(expected):
        raise ValueError("Incomplete benchmark dataset")
    return {
        "dataset": dataset["dataset"],
        "dataset_hash": hashlib.sha256(dataset_bytes).hexdigest(),
        "query_count": len(seen),
        "provenance_validated": True,
    }, dataset


def validate_benchmark_input(rows: list, dataset_path: Path) -> dict:
    provenance, _ = validate_benchmark_snapshot(rows, dataset_path.read_bytes())
    return provenance
