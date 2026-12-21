from unittest.mock import AsyncMock, MagicMock

import pytest

from rag.embedding_service import EmbeddingService


@pytest.mark.asyncio
async def test_embedding_returns_vectors():
    client = MagicMock()
    client.embeddings.create = AsyncMock()

    first = [0.1, 0.2] + [0.0] * 1534
    second = [0.3, 0.4] + [0.0] * 1534
    response = MagicMock()
    response.data = [
        MagicMock(index=1, embedding=second),
        MagicMock(index=0, embedding=first),
    ]
    client.embeddings.create.return_value = response

    service = EmbeddingService(client=client)
    vectors = await service.embed_texts(["Python", "LangGraph"])

    assert vectors == [first, second]
    client.embeddings.create.assert_awaited_once_with(
        model="text-embedding-3-small",
        input=["Python", "LangGraph"],
    )


@pytest.mark.asyncio
async def test_embedding_empty_input():
    client = MagicMock()
    client.embeddings.create = AsyncMock()
    service = EmbeddingService(client=client)

    assert await service.embed_texts([]) == []
    client.embeddings.create.assert_not_awaited()


@pytest.mark.asyncio
async def test_embedding_rejects_blank_text():
    service = EmbeddingService(client=MagicMock())
    with pytest.raises(ValueError):
        await service.embed_texts(["Python", " "])


@pytest.mark.asyncio
async def test_embedding_rejects_wrong_vector_count():
    client = MagicMock()
    client.embeddings.create = AsyncMock()
    response = MagicMock()
    response.data = [MagicMock(index=0, embedding=[0.1] * 1536)]
    client.embeddings.create.return_value = response
    service = EmbeddingService(client=client)

    with pytest.raises(ValueError):
        await service.embed_texts(["Python", "LangGraph"])


@pytest.mark.asyncio
@pytest.mark.parametrize("indices", [[0,0],[0,2],[True,0],[-1,0]])
async def test_embedding_rejects_duplicate_or_invalid_response_indices(indices):
    client = MagicMock()
    client.embeddings.create = AsyncMock(return_value=MagicMock(data=[
        MagicMock(index=index, embedding=[0.1]*1536) for index in indices
    ]))
    with pytest.raises(ValueError, match="indices"):
        await EmbeddingService(client=client).embed_texts(["a","b"])


@pytest.mark.asyncio
@pytest.mark.parametrize("value", [float("nan"),float("inf"),True,"0.1",1e100,0.0])
async def test_embedding_rejects_invalid_vector_values(value):
    client = MagicMock()
    client.embeddings.create = AsyncMock(return_value=MagicMock(data=[
        MagicMock(index=0, embedding=[value]*1536)
    ]))
    with pytest.raises(ValueError):
        await EmbeddingService(client=client).embed_texts(["a"])
