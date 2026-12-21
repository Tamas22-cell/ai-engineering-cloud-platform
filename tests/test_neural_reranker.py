from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
import sys

import pytest
from rag import neural_reranker as nr
from rag import advanced_retrieval as ar
from api.rag import RAGAskRequest, ask_document, ask_multi_agent_document
from fastapi import HTTPException


def test_rank_preserves_sources_and_reorders():
    rows = [{"document_id":"a","text":"first"}, {"document_id":"b","text":"second"}]
    ranked = nr.rank_candidates("query", rows, [0.1, 0.9], 1)
    assert ranked == [{**rows[1], "rerank_score":0.9}]
    assert "rerank_score" not in rows[1]


@pytest.mark.parametrize("scores", [[0.1], [float("nan"), 0.2], [[0.1], [0.2]], [float("inf"), 0.1]])
def test_invalid_scores_fail_closed(scores):
    with pytest.raises(ValueError):
        nr.rank_candidates("q", [{}, {}], scores, 2)


@pytest.mark.asyncio
@pytest.mark.parametrize("endpoint", [ask_document, ask_multi_agent_document])
async def test_disabled_neural_mode_fails_before_provider_or_database(monkeypatch, endpoint):
    monkeypatch.delenv("RAG_NEURAL_RERANKER_PATH", raising=False)
    db = AsyncMock()
    with pytest.raises(HTTPException) as exc:
        await endpoint(RAGAskRequest(question="q", retrieval_mode="neural"), user=SimpleNamespace(id="u"), db=db)
    assert exc.value.status_code == 503
    db.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_local_model_only_and_bounded_candidates(monkeypatch, tmp_path):
    monkeypatch.setenv("RAG_NEURAL_RERANKER_PATH", str(tmp_path))
    model = Mock()
    model.predict.side_effect = lambda pairs, **kw: list(range(len(pairs)))
    factory = Mock(return_value=model)
    monkeypatch.setitem(sys.modules, "sentence_transformers", SimpleNamespace(CrossEncoder=factory))
    monkeypatch.setattr(nr, "_model", None)
    monkeypatch.setattr(nr, "_model_path", None)
    rows = [{"document_id":str(i), "text":"x"*9000} for i in range(60)]
    ranked = await nr.rerank_neural("q", rows, 2)
    assert [r["document_id"] for r in ranked] == ["39","38"]
    factory.assert_called_once_with(str(tmp_path.resolve()), device="cpu", local_files_only=True, trust_remote_code=False, max_length=512)
    pairs = model.predict.call_args.args[0]
    assert len(pairs) == 40
    assert len(pairs[0][1]) == 8000


@pytest.mark.asyncio
async def test_neural_worker_refuses_concurrent_work(monkeypatch,tmp_path):
    monkeypatch.setenv("RAG_NEURAL_RERANKER_PATH",str(tmp_path))
    assert nr._lock.acquire(blocking=False)
    try:
        with pytest.raises(nr.NeuralRerankerUnavailable, match="busy"):
            await nr.rerank_neural("q", [{"text":"x"}],1)
    finally:
        nr._lock.release()
