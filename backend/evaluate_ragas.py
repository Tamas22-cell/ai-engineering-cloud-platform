"""Optional Ragas evaluator for public benchmark reports, not private PDFs."""
import argparse
import hashlib
from core.benchmark_provenance import validate_benchmark_input
import asyncio
import json
import math
from pathlib import Path
from importlib.metadata import version

async def score_rows(rows, scorers):
    if not rows:
        raise ValueError("Empty evaluation dataset")
    results = []
    for row in rows:
        question, answer, contexts, reference = (row[k] for k in ("user_input", "response", "retrieved_contexts", "reference"))
        if not all(isinstance(s, str) and s.strip() for s in (question, answer, reference)):
            raise ValueError("Missing question, answer or reference")
        if not isinstance(contexts, list) or not contexts or not all(isinstance(s, str) and s.strip() for s in contexts):
            raise ValueError("Invalid contexts")
        metrics = {}
        for name, (scorer, fields) in scorers.items():
            value = float((await scorer.ascore(**{k: row[k] for k in fields})).value)
            if not math.isfinite(value) or not 0 <= value <= 1:
                raise ValueError(f"Invalid {name} score")
            metrics[name] = value
        results.append({"user_input": question, "metrics": metrics})
    return {"sample_count": len(results), "metrics": {name: sum(r["metrics"][name] for r in results)/len(results) for name in scorers}, "results": results}

async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="JSON array of public benchmark rows")
    parser.add_argument("--model", required=True, help="Explicit judge model")
    parser.add_argument("--provider", choices=("openai", "ollama"), default="openai")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--allow-provider-transfer", action="store_true", help="Consent to send benchmark text to OpenAI")
    args = parser.parse_args()
    if args.provider == "openai" and not args.allow_provider_transfer:
        parser.error("Provider transfer requires explicit consent; never submit private documents")
    from openai import AsyncOpenAI
    from ragas.llms import llm_factory
    from ragas.metrics.collections import Faithfulness, ContextPrecision, ContextRecall
    rows = json.loads(args.input.read_text(encoding="utf-8"))

    provenance = validate_benchmark_input(
        rows,
        Path(__file__).parent / "rag" / "evaluation_dataset.json",
    )
    client_options = {"timeout": 300.0, "max_retries": 1}
    if args.provider == "ollama":
        client_options.update(base_url="http://127.0.0.1:11434/v1", api_key="ollama")
    async with AsyncOpenAI(**client_options) as client:
        llm = llm_factory(args.model, client=client)
        scorers = {
            "faithfulness": (Faithfulness(llm=llm), ("user_input", "response", "retrieved_contexts")),
            "context_precision": (ContextPrecision(llm=llm), ("user_input", "reference", "retrieved_contexts")),
            "context_recall": (ContextRecall(llm=llm), ("user_input", "reference", "retrieved_contexts")),
        }
        report = await score_rows(rows, scorers)
    report.update({"engine": "ragas", "engine_version": version("ragas"), "judge_model": args.model, "judge_provider": args.provider})
    report["input_hash"] = hashlib.sha256(
        args.input.read_bytes()
    ).hexdigest()

    report.update(provenance)

    args.output.write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")

if __name__ == "__main__":
    asyncio.run(main())
