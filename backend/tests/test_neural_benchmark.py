"""Offline fixture checks for neural benchmark integration."""
import asyncio
import json

import pytest

import evaluate_rag_embeddings as benchmark
from rag.neural_reranker import NeuralRerankerUnavailable


@pytest.fixture
def public_corpus(tmp_path, monkeypatch):
    dataset = tmp_path / "dataset.json"
    dataset.write_text(json.dumps({
        "dataset": "fixture",
        "top_k": 2,
        "passages": [
            {"id": "a", "text": "first"},
            {"id": "b", "text": "second"},
            {"id": "c", "text": "third"},
        ],
        "queries": [{"question": "question", "relevant_passage_ids": ["c"]}],
    }), encoding="utf-8")
    monkeypatch.setattr(benchmark, "DATASET_PATH", dataset)

    class Embeddings:
        provider = "ollama"

        async def embed_texts(self, texts):
            assert texts == ["first", "second", "third", "question"]
            return [[1, 0], [1, 1], [0, 1], [1, 0]]

    monkeypatch.setattr(benchmark, "EmbeddingService", Embeddings)
    monkeypatch.setattr(benchmark, "configured_path", lambda: str(tmp_path / "fixture-model"))


def test_vector_default(public_corpus):
    report = asyncio.run(benchmark.evaluate())
    assert report["retrieval_mode"] == "vector"
    assert report["candidate_k"] == 2
    assert report["reranker_name"] is None
    assert report["results"][0]["retrieved_passage_ids"] == ["a", "b"]
    assert report["recall_at_k"] == 0


def test_neural_reorders_wider_candidate_pool(public_corpus, monkeypatch):
    async def rank(question, candidates, k):
        assert question == "question"
        assert [row["id"] for row in candidates] == ["a", "b", "c"]
        assert k == 2
        return [candidates[2], candidates[0]]

    monkeypatch.setattr(benchmark, "rerank_neural", rank)
    report = asyncio.run(benchmark.evaluate(retrieval_mode="neural"))
    assert report["candidate_k"] == 3
    assert report["reranker_name"] == "fixture-model"
    assert report["retrieval_mode"] == "neural"
    assert report["results"][0]["retrieved_passage_ids"] == ["c", "a"]
    assert report["recall_at_k"] == report["mrr_at_k"] == 1


@pytest.mark.parametrize("ids", [["c", "c"], ["c", "unknown"], ["c"]])
def test_invalid_neural_ranking_rejected(public_corpus, monkeypatch, ids):
    async def rank(question, candidates, k):
        return [{"id": i} for i in ids]

    monkeypatch.setattr(benchmark, "rerank_neural", rank)
    with pytest.raises(ValueError, match="Invalid neural ranking"):
        asyncio.run(benchmark.evaluate(retrieval_mode="neural"))


def test_missing_model_fails_before_embeddings(public_corpus, monkeypatch):
    def unavailable():
        raise NeuralRerankerUnavailable("not configured")

    def forbidden():
        pytest.fail("Embedding provider must not be initialized")

    monkeypatch.setattr(benchmark, "configured_path", unavailable)
    monkeypatch.setattr(benchmark, "EmbeddingService", forbidden)
    with pytest.raises(NeuralRerankerUnavailable):
        asyncio.run(benchmark.evaluate(retrieval_mode="neural"))
