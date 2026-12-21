import hashlib
import json
from pathlib import Path


def validate_benchmark_input(
    rows: list,
    dataset_path: Path,
) -> dict:

    dataset_bytes = dataset_path.read_bytes()
    dataset = json.loads(dataset_bytes)

    if not isinstance(rows, list) or not rows or not dataset.get("passages") or not dataset.get("queries"):
        raise ValueError("Empty or invalid benchmark dataset")

    passages = {
        p["id"]: p["text"]
        for p in dataset["passages"]
    }

    if len(passages) != len(dataset["passages"]):
        raise ValueError("Duplicate passage IDs")

    expected = {
        q["question"]: " ".join(
            passages[i]
            for i in sorted(q["relevant_passage_ids"])
        )
        for q in dataset["queries"]
    }

    if len(expected) != len(dataset["queries"]):
        raise ValueError("Duplicate dataset questions")

    seen = set()

    for row in rows:
        question = row["user_input"]

        if question not in expected:
            raise ValueError("Unknown benchmark question")

        if question in seen:
            raise ValueError("Duplicate benchmark question")

        if row["reference"] != expected[question]:
            raise ValueError("Reference mismatch")

        contexts = row["retrieved_contexts"]

        if not isinstance(contexts, list) or not contexts or any(
            context not in passages.values()
            for context in contexts
        ):
            raise ValueError("Invalid retrieval context")

        seen.add(question)

    if seen != set(expected):
        raise ValueError("Incomplete benchmark dataset")

    return {
        "dataset": dataset["dataset"],
        "dataset_hash": hashlib.sha256(
            dataset_bytes
        ).hexdigest(),
        "query_count": len(seen),
        "provenance_validated": True,
    }
