"""Generate actual public benchmark responses using platform retrieval and generation."""
import asyncio
import argparse
import json
from pathlib import Path
from evaluate_rag_embeddings import evaluate, DATASET_PATH
from rag.answer_generator import RAGAnswerGenerator

async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--retrieval-output", required=True, type=Path, help="Save the exact retrieval rankings used for generation")
    parser.add_argument("--allow-provider-transfer", action="store_true", help="Allow configured nonlocal providers for the public benchmark")
    parser.add_argument("--top-k", type=int, help="Override the public benchmark retrieval depth; default is dataset top-k")
    parser.add_argument("--retrieval-mode", choices=("vector", "neural"), default="vector")
    args = parser.parse_args()
    from core.config import settings
    if not args.allow_provider_transfer and (settings.llm_provider.lower() != "ollama" or settings.embedding_provider.lower() != "ollama"):
        parser.error("Nonlocal benchmark providers require explicit consent")
    if len({args.output.resolve(), args.retrieval_output.resolve(), DATASET_PATH.resolve()}) != 3:
        parser.error("Benchmark output paths must be distinct")
    dataset = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    passages = {p["id"]: p["text"] for p in dataset["passages"]}
    if args.top_k is not None and not 1 <= args.top_k <= len(passages):
        parser.error("--top-k must be between 1 and the number of dataset passages")
    if args.retrieval_mode == "neural":
        retrieval = await evaluate(args.top_k, retrieval_mode="neural")
    else:
        retrieval = await evaluate(args.top_k)
    generator = RAGAnswerGenerator()
    rows = []
    for item in retrieval["results"]:
        contexts = [passages[i] for i in item["retrieved_passage_ids"]]
        answer = await generator.generate_answer(item["question"], [{"text": passages[i], "source": i, "page": 1} for i in item["retrieved_passage_ids"]])
        if "fallback" in answer.get("usage", {}).get("model", ""):
            raise RuntimeError("Generation fallback is not a valid benchmark response")
        rows.append({"user_input": item["question"], "response": answer["answer"], "retrieved_contexts": contexts, "reference": " ".join(passages[i] for i in item["relevant_passage_ids"])})
    args.output.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
    args.retrieval_output.write_text(json.dumps(retrieval, indent=2, ensure_ascii=False), encoding="utf-8")

if __name__ == "__main__":
    asyncio.run(main())
