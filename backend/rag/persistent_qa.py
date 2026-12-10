from __future__ import annotations

import os
from functools import lru_cache
from typing import Literal, Protocol, Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from rag.embedding_service import EmbeddingService
from rag.persistent_search import search_stored_documents
from rag.keyword_search import search_stored_documents_lexical
from rag.hybrid_retriever import (
    Reranker,
    SearchHit,
    SentenceTransformerReranker,
    reciprocal_rank_fusion,
    rerank_candidates,
)
from rag.answer_generator import RAGAnswerGenerator


class EmbeddingProvider(Protocol):
    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Create one embedding for each input text."""


class AnswerProvider(Protocol):
    async def generate_answer(
        self, question: str, documents: Sequence[SearchHit]
    ) -> dict:
        """Generate an answer grounded in the supplied search results."""


@lru_cache(maxsize=1)
def _configured_reranker() -> Reranker | None:
    model_name = os.getenv("RAG_RERANKER_MODEL", "").strip()
    return SentenceTransformerReranker(model_name) if model_name else None


class PersistentRAGQuestionAnswering:
    """RAG service with injectable providers and selectable retrieval strategy."""

    def __init__(
        self,
        embedding_service: EmbeddingProvider | None = None,
        answer_generator: AnswerProvider | None = None,
        reranker: Reranker | None = None,
    ) -> None:
        self.embedding_service = embedding_service or EmbeddingService()
        self.answer_generator = answer_generator or RAGAnswerGenerator()
        self.reranker = reranker if reranker is not None else _configured_reranker()

    async def ask(
        self,
        db: AsyncSession,
        user_id: str,
        question: str,
        top_k: int = 5,
        retrieval_mode: Literal["semantic", "hybrid"] = "semantic",
    ) -> dict:
        if not isinstance(question, str) or not question.strip():
            raise ValueError("Question cannot be empty")
        if not 1 <= top_k <= 20:
            raise ValueError("top_k must be between 1 and 20")
        if retrieval_mode not in ("semantic", "hybrid"):
            raise ValueError("Unsupported retrieval mode")

        vectors = await self.embedding_service.embed_texts([question])
        if len(vectors) != 1:
            raise ValueError("Invalid query embedding response")

        if retrieval_mode == "semantic":
            documents = await search_stored_documents(
                db=db,
                user_id=user_id,
                query_embedding=vectors[0],
                top_k=top_k,
            )
        else:
            candidate_k = min(max(top_k * 4, 20), 100)
            semantic_hits = await search_stored_documents(
                db=db,
                user_id=user_id,
                query_embedding=vectors[0],
                top_k=candidate_k,
            )
            keyword_hits = await search_stored_documents_lexical(
                db=db,
                user_id=user_id,
                query=question,
                top_k=candidate_k,
            )
            semantic_ranked: list[SearchHit] = [
                {**hit, "semantic_score": float(hit.get("score", 0.0))}
                for hit in semantic_hits
            ]
            keyword_ranked: list[SearchHit] = [
                {**hit, "keyword_score": float(hit.get("keyword_score", 0.0))}
                for hit in keyword_hits
            ]
            fused = reciprocal_rank_fusion(
                [semantic_ranked, keyword_ranked],
                limit=candidate_k,
            )
            documents = await rerank_candidates(
                question, fused, top_k, self.reranker
            )

        return await self.answer_generator.generate_answer(
            question,
            documents,
        )
