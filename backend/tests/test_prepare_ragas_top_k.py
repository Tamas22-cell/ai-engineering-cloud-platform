"""Exercise the public generation CLI with fixture providers, not live inference."""
import asyncio
import json

import pytest

import prepare_ragas_benchmark as benchmark
from core.config import settings


@pytest.mark.parametrize("requested_k,expected_k", [(None, 3), (2, 2)])
def test_generation_uses_selected_retrieval_depth(tmp_path, monkeypatch, requested_k, expected_k):
    dataset_path = tmp_path / "dataset.json"
    dataset_path.write_text(json.dumps({
        "top_k": 3,
        "passages": [{"id": name, "text": name + " text"} for name in ("a", "b", "c")],
    }), encoding="utf-8")
    monkeypatch.setattr(benchmark, "DATASET_PATH", dataset_path)
    monkeypatch.setattr(settings, "llm_provider", "ollama")
    monkeypatch.setattr(settings, "embedding_provider", "ollama")
    output, retrieval_output = tmp_path / "input.json", tmp_path / "retrieval.json"
    argv = ["prepare_ragas_benchmark.py", "--output", str(output),
            "--retrieval-output", str(retrieval_output)]
    if requested_k is not None:
        argv += ["--top-k", str(requested_k)]
    monkeypatch.setattr("sys.argv", argv)

    async def evaluate(k=None):
        assert k == requested_k
        return {"top_k": expected_k, "results": [{
            "question": "fixture question", "relevant_passage_ids": ["b"],
            "retrieved_passage_ids": ["a", "b", "c"][:expected_k],
        }]}

    class Generator:
        async def generate_answer(self, question, contexts):
            assert question == "fixture question"
            assert [item["source"] for item in contexts] == ["a", "b", "c"][:expected_k]
            return {"answer": "fixture answer", "usage": {"model": "fixture"}}

    monkeypatch.setattr(benchmark, "evaluate", evaluate)
    monkeypatch.setattr(benchmark, "RAGAnswerGenerator", Generator)
    asyncio.run(benchmark.main())
    rows = json.loads(output.read_text(encoding="utf-8"))
    report = json.loads(retrieval_output.read_text(encoding="utf-8"))
    assert report["top_k"] == expected_k
    assert rows[0]["retrieved_contexts"] == [name + " text" for name in ["a", "b", "c"][:expected_k]]
    assert rows[0]["reference"] == "b text"


@pytest.mark.parametrize("k", [0, -1, 4])
def test_invalid_top_k_rejected_before_provider_calls(tmp_path, monkeypatch, k):
    dataset_path = tmp_path / "dataset.json"
    dataset_path.write_text(json.dumps({
        "top_k": 3,
        "passages": [{"id": name, "text": name} for name in ("a", "b", "c")],
    }), encoding="utf-8")
    monkeypatch.setattr(benchmark, "DATASET_PATH", dataset_path)
    monkeypatch.setattr(settings, "llm_provider", "ollama")
    monkeypatch.setattr(settings, "embedding_provider", "ollama")
    output, retrieval_output = tmp_path / "input.json", tmp_path / "retrieval.json"
    monkeypatch.setattr("sys.argv", [
        "prepare_ragas_benchmark.py", "--output", str(output),
        "--retrieval-output", str(retrieval_output), "--top-k", str(k),
    ])

    async def forbidden(*args):
        pytest.fail("Invalid depth must not call retrieval")

    monkeypatch.setattr(benchmark, "evaluate", forbidden)
    with pytest.raises(SystemExit) as exc:
        asyncio.run(benchmark.main())
    assert exc.value.code == 2
    assert not output.exists()
    assert not retrieval_output.exists()
