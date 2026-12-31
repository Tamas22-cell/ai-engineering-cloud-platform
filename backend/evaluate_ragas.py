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


def checked_score(raw, name):
    if isinstance(raw, bool) or not isinstance(raw, Real):
        raise ValueError(f"Invalid {name} score")
    value = float(raw)
    if not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError(f"Invalid {name} score")
    return value


def validate_checkpoint_prefix(rows, scorers, saved):
    if not isinstance(saved, list) or len(saved) > len(rows):
        raise ValueError("Invalid checkpoint length")
    results = []
    for row, item in zip(rows, saved):
        if not isinstance(item, dict) or item.get("user_input") != row["user_input"]:
            raise ValueError("Checkpoint question order mismatch")
        metrics = item.get("metrics")
        if not isinstance(metrics, dict) or set(metrics) != set(scorers):
            raise ValueError("Checkpoint metric mismatch")
        results.append({"user_input": row["user_input"], "metrics": {
            name: checked_score(metrics[name], name) for name in scorers
        }})
    return results


async def score_rows(rows, scorers, *, saved=None, on_row=None):
    validate_rows(rows)  # Reject every malformed row before making any judge calls.
    if not scorers:
        raise ValueError("Missing evaluation metrics")
    results = validate_checkpoint_prefix(rows, scorers, [] if saved is None else saved)
    for row in rows[len(results):]:
        metrics = {}
        for name, (scorer, fields) in scorers.items():
            raw = (await scorer.ascore(**{k: row[k] for k in fields})).value
            metrics[name] = checked_score(raw, name)
        results.append({"user_input": row["user_input"], "metrics": metrics})
        if on_row is not None:
            on_row(results)
    return {
        "sample_count": len(results),
        "metrics": {name: sum(r["metrics"][name] for r in results) / len(results) for name in scorers},
        "results": results,
    }


async def evaluate_with_provider(rows, model, provider, *, checkpoint=None, resume=False, identity=None):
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
        engine_version = version("ragas")
        metadata = {
            "schema_version": 1, "status": "CHECKPOINT_NOT_EVIDENCE",
            "judge_model": model, "judge_provider": provider,
            "engine_version": engine_version, "identity": identity,
            "metrics": list(scorers),
        }
        saved = []
        if checkpoint is not None and resume:
            stored = strict_json(checkpoint.read_bytes())
            if not isinstance(stored, dict) or any(stored.get(k) != v for k, v in metadata.items()):
                raise ValueError("Checkpoint identity mismatch")
            saved = validate_checkpoint_prefix(rows, scorers, stored.get("results"))
            print(f"RAGAS resumed: {len(saved)}/{len(rows)}", flush=True)

        def progress(results):
            if checkpoint is not None:
                write_report(checkpoint, {**metadata, "results": results})
            print(f"RAGAS progress: {len(results)}/{len(rows)}", flush=True)

        if checkpoint is not None and not resume:
            write_report(checkpoint, {**metadata, "results": []})
        report = await score_rows(rows, scorers, saved=saved, on_row=progress)
    report["engine_version"] = engine_version
    return report


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="JSON array of public benchmark rows")
    parser.add_argument("--model", required=True, help="Explicit judge model")
    parser.add_argument("--provider", choices=("openai", "ollama"), default="openai")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--allow-provider-transfer", action="store_true", help="Consent to send benchmark text to OpenAI")
    parser.add_argument("--checkpoint", type=Path, help="Local trusted progress file; not quality evidence")
    parser.add_argument("--resume", action="store_true", help="Resume a trusted local checkpoint using the same judge model")
    args = parser.parse_args()
    if args.resume and args.checkpoint is None:
        parser.error("--resume requires --checkpoint")
    if args.checkpoint is not None:
        if args.provider != "ollama":
            parser.error("Checkpoint support is local Ollama only")
        if args.checkpoint.resolve() in {args.input.resolve(), DATASET_PATH.resolve(), args.output.resolve()}:
            parser.error("Checkpoint must be separate from input, dataset and output")
        if args.resume != args.checkpoint.is_file():
            parser.error("Use --resume only with an existing trusted checkpoint; fresh runs require a new path")
        if args.checkpoint.exists() and not args.checkpoint.is_file():
            parser.error("Checkpoint must be a regular file")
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
        if args.checkpoint is None:
            report = await evaluate_with_provider(rows, args.model, args.provider)
        else:
            report = await evaluate_with_provider(
                rows, args.model, args.provider, checkpoint=args.checkpoint,
                resume=args.resume, identity={
                    "input_hash": input_hash, "dataset_hash": provenance["dataset_hash"],
                    "evaluator_hash": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                },
            )
            report["checkpoint_used"] = True
            report["checkpoint_resumed"] = args.resume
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
