from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from rag import advanced_retrieval as ar

def row(n, value, doc="a", page=1):
    return {"document_id":doc, "source":"test.pdf", "page":page, "chunk":n,"text":value,"score":0.5}

def test_fusion_rewards_agreement_and_deduplicates():
    a,b,c = row(1,"alpha"),row(2,"beta"),row(3,"gamma")
    assert [r["chunk"] for r in ar.fuse([a,b],[c,b])][0] == 2
    assert len(ar.fuse([a,b],[c,b])) == 3

def test_lexical_rerank():
    a,b = row(1,"unrelated"),row(2,"quantum algorithm")
    assert ar.rerank("quantum algorithm", [a,b])[0] == b

def test_graph_expands_adjacent_evidence():
    a,b,c = row(1,"alpha"),row(2,"additional evidence"),row(3,"unrelated",doc="b")
    assert ar.expand_graph([a,c],[a,b,c],2) == [a,b]

@pytest.mark.asyncio
async def test_scoped_advanced_queries(monkeypatch):
    a = row(1,"quantum algorithm")
    search = AsyncMock(return_value=[a])
    monkeypatch.setattr(ar,"search_stored_documents",search)
    db = AsyncMock()
    result = MagicMock()
    result.all.return_value = [(SimpleNamespace(document_id="a",page=1,chunk_number=1,text=a["text"]),"test.pdf")]
    db.execute.return_value = result
    for mode in ("hybrid","rerank","graph"):
        assert (await ar.retrieve_advanced(db,"owner","quantum algorithm",[1.0],2,mode))[0]["document_id"] == "a"
    assert search.await_args.args[1] == "owner"
    for call in db.execute.await_args_list:
        statement = call.args[0]
        assert "documents.user_id" in str(statement)
        assert "owner" in statement.compile().params.values()

@pytest.mark.asyncio
async def test_invalid_mode_does_not_query():
    db = AsyncMock()
    with pytest.raises(ValueError):
        await ar.retrieve_advanced(db,"owner","query",[1.0],2,"invalid")
    db.execute.assert_not_awaited()
