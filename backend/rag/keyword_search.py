from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from models.document import Document
from models.document_chunk import DocumentChunk


_TOKEN_RE = re.compile(r"[\\w]+", flags=re.UNICODE)


def _tokens(value: str) -> list[str]:
    return [token.casefold() for token in _TOKEN_RE.findall(value)]


def _bm25_scores(query_tokens: list[str], documents: list[str]) -> list[float]:
    """Small-corpus BM25 fallback for local/non-PostgreSQL development."""
    tokenized = [_tokens(document) for document in documents]
    if not tokenized or not query_tokens:
        return [0.0] * len(documents)

    document_frequency: Counter[str] = Counter()
    for tokens in tokenized:
        document_frequency.update(set(tokens))

    average_length = sum(map(len, tokenized)) / len(tokenized) or 1.0
    k1, b = 1.5, 0.75
    scores: list[float] = []

    for tokens in tokenized:
        frequencies = Counter(tokens)
        score = 0.0
        for term in set(query_tokens):
            frequency = frequencies[term]
            if not frequency:
                continue
            df = document_frequency[term]
            inverse_frequency = math.log(
                1.0 + (len(tokenized) - df + 0.5) / (df + 0.5)
            )
            denominator = frequency + k1 * (
                1.0 - b + b * len(tokens) / average_length
            )
            score += inverse_frequency * (
                frequency * (k1 + 1.0) / denominator
            )
        scores.append(score)
    return scores


async def search_stored_documents_lexical(
    db: AsyncSession,
    user_id: str,
    query: str,
    top_k: int = 20,
) -> list[dict[str, Any]]:
    """Search a user's chunks lexically, without crossing document ownership."""
    if not query or not query.strip():
        raise ValueError("Query cannot be empty")
    if not 1 <= top_k <= 100:
        raise ValueError("top_k must be between 1 and 100")

    dialect = db.get_bind().dialect.name
    if dialect == "postgresql":
        statement = text("""
            SELECT c.document_id, d.filename AS source, c.page,
                   c.chunk_number AS chunk, c.text,
                   ts_rank_cd(
                       to_tsvector('simple', coalesce(c.text, '')),
                       websearch_to_tsquery('simple', :query)
                   ) AS keyword_score
            FROM document_chunks c
            JOIN documents d ON d.id = c.document_id
            WHERE d.user_id = :user_id
              AND to_tsvector('simple', coalesce(c.text, ''))
                  @@ websearch_to_tsquery('simple', :query)
            ORDER BY keyword_score DESC, c.document_id, c.chunk_number
            LIMIT :top_k
        """)
        result = await db.execute(
            statement,
            {"user_id": user_id, "query": query, "top_k": top_k},
        )
        return [dict(row) for row in result.mappings().all()]

    statement = (
        select(DocumentChunk, Document.filename)
        .join(Document, DocumentChunk.document_id == Document.id)
        .where(Document.user_id == user_id)
    )
    result = await db.execute(statement)
    rows = result.all()
    query_tokens = _tokens(query)
    texts = [str(chunk.text or "") for chunk, _filename in rows]
    scores = _bm25_scores(query_tokens, texts)

    matches: list[dict[str, Any]] = []
    for (chunk, filename), score in zip(rows, scores, strict=True):
        if score <= 0:
            continue
        matches.append({
            "document_id": chunk.document_id,
            "source": filename,
            "page": chunk.page,
            "chunk": chunk.chunk_number,
            "text": chunk.text,
            "keyword_score": float(score),
        })

    matches.sort(key=lambda item: item["keyword_score"], reverse=True)
    return matches[:top_k]
