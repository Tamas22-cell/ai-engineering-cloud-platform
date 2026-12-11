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
    args = parser.parse_args()
    dataset = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    passages = {p["id"]: p["text"] for p in dataset["passages"]}
    retrieval = await evaluate()
    generator = RAGAnswerGenerator()
    rows = []
    for item in retrieval["results"]:
        contexts = [passages[i] for i in item["retrieved_passage_ids"]]
        answer = await generator.generate_answer(item["question"], [{"text": passages[i], "source": i, "page": 1} for i in item["retrieved_passage_ids"]])
        if "fallback" in answer.get("usage", {}).get("model", ""):
            raise RuntimeError("Generation fallback is not a valid benchmark response")
        rows.append({"user_input": item["question"], "response": answer["answer"], "retrieved_contexts": contexts, "reference": " ".join(passages[i] for i in item["relevant_passage_ids"])})
    args.output.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")

if __name__ == "__main__":
    asyncio.run(main())
