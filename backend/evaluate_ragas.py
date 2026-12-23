"""Optional RAGAS evaluator for public benchmark reports, not private PDFs."""
import argparse
import asyncio
import hashlib
import math
from importlib.metadata import version
from numbers import Real
from pathlib import Path

from core.benchmark_provenance import strict_json, validate_benchmark_input
from run_quality_gate import write_report

DATASET_PATH = Path(__file__).parent / "rag" / "evaluation_dataset.json"


def validate_rows(rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError("Empty or invalid evaluation dataset")
    seen = set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Invalid evaluation row")
        question, answer, contexts, reference = (
            row[k] for k in ("user_input", "response", "retrieved_contexts", "reference")
        )
        if not all(isinstance(s, str) and s.strip() for s in (question, answer, reference)):
            raise ValueError("Missing question, answer or reference")
        if question in seen:
            raise ValueError("Duplicate evaluation question")
        seen.add(question)
        if not isinstance(contexts, list) or not contexts or not all(
            isinstance(s, str) and s.strip() for s in contexts
        ):
            raise ValueError("Invalid contexts")


def load_benchmark(input_path, dataset_path):
    # Hash the very bytes that are parsed, not a second read after model calls.
    raw = input_path.read_bytes()
    rows = strict_json(raw)
    validate_rows(rows)
    provenance = validate_benchmark_input(rows, dataset_path)
    return rows, provenance, hashlib.sha256(raw).hexdigest()


async def score_rows(rows, scorers):
    validate_rows(rows)  # Reject every malformed row before making any judge calls.
    if not scorers:
        raise ValueError("Missing evaluation metrics")
    results = []
    for row in rows:
        metrics = {}
        for name, (scorer, fields) in scorers.items():
            raw = (await scorer.ascore(**{k: row[k] for k in fields})).value
            if isinstance(raw, bool) or not isinstance(raw, Real):
                raise ValueError(f"Invalid {name} score")
            value = float(raw)
            if not math.isfinite(value) or not 0 <= value <= 1:
                raise ValueError(f"Invalid {name} score")
            metrics[name] = value
        results.append({"user_input": row["user_input"], "metrics": metrics})
    return {
        "sample_count": len(results),
        "metrics": {name: sum(r["metrics"][name] for r in results) / len(results) for name in scorers},
        "results": results,
    }


async def evaluate_with_provider(rows, model, provider):
    from openai import AsyncOpenAI
    from ragas.llms import llm_factory
    from ragas.metrics.collections import Faithfulness, ContextPrecision, ContextRecall

    client_options = {"timeout": 300.0, "max_retries": 1}
    if provider == "ollama":
        client_options.update(base_url="http://127.0.0.1:11434/v1", api_key="ollama")
    async with AsyncOpenAI(**client_options) as client:
        llm = llm_factory(model, client=client)
        scorers = {
            "faithfulness": (Faithfulness(llm=llm), ("user_input", "response", "retrieved_contexts")),
            "context_precision": (ContextPrecision(llm=llm), ("user_input", "reference", "retrieved_contexts")),
            "context_recall": (ContextRecall(llm=llm), ("user_input", "reference", "retrieved_contexts")),
        }
        report = await score_rows(rows, scorers)
    report["engine_version"] = version("ragas")
    return report


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="JSON array of public benchmark rows")
    parser.add_argument("--model", required=True, help="Explicit judge model")
    parser.add_argument("--provider", choices=("openai", "ollama"), default="openai")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--allow-provider-transfer", action="store_true", help="Consent to send benchmark text to OpenAI")
    args = parser.parse_args()
    if args.output.resolve() in {args.input.resolve(), DATASET_PATH.resolve()}:
        parser.error("Output must not overwrite benchmark input or dataset")
    if args.provider == "openai" and not args.allow_provider_transfer:
        parser.error("Provider transfer requires explicit consent; never submit private documents")

    # An interrupted or failed evaluation must not leave the old report looking current.
    # This marker intentionally has no scores or verified provenance.
    write_report(args.output, {"status": "IN_PROGRESS", "provenance_validated": False})
    try:
        if not args.model.strip():
            raise ValueError("Missing judge model")
        rows, provenance, input_hash = load_benchmark(args.input, DATASET_PATH)
        report = await evaluate_with_provider(rows, args.model, args.provider)
        report.update({
            "status": "COMPLETED", "engine": "ragas",
            "judge_model": args.model, "judge_provider": args.provider,
            "input_hash": input_hash, **provenance,
        })
        write_report(args.output, report)
    except Exception as exc:
        # CLI boundary: provider errors may contain private request details.
        write_report(args.output, {"status": "FAILED", "provenance_validated": False})
        print(f"RAGAS evaluation failed: {type(exc).__name__}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
