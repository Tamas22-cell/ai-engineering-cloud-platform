from __future__ import annotations

import asyncio
from typing import Any, Protocol, Sequence, TypedDict


class SearchHit(TypedDict, total=False):
    document_id: str | int
    source: str
    page: int | None
    chunk: int
    text: str
    score: float
    semantic_score: float
    keyword_score: float
    rerank_score: float


class Reranker(Protocol):
    async def rerank(
        self, query: str, candidates: Sequence[SearchHit], top_k: int
    ) -> list[SearchHit]:
        """Return the candidates ordered by query relevance."""


def _hit_key(hit: SearchHit) -> tuple[str, str, str]:
    document_id = str(hit.get("document_id", ""))
    page = str(hit.get("page", ""))
    chunk = str(hit.get("chunk", ""))
    if document_id or page or chunk:
        return document_id, page, chunk
    return str(hit.get("source", "")), "", str(hit.get("text", ""))


def reciprocal_rank_fusion(
    rankings: Sequence[Sequence[SearchHit]],
    *,
    limit: int,
    rank_constant: int = 60,
) -> list[SearchHit]:
    """Fuse independently ranked results without mixing incomparable scores."""
    if limit < 1:
        raise ValueError("limit must be positive")
    if rank_constant < 1:
        raise ValueError("rank_constant must be positive")

    fused: dict[tuple[str, str, str], SearchHit] = {}
    scores: dict[tuple[str, str, str], float] = {}

    for ranking in rankings:
        for rank, hit in enumerate(ranking, start=1):
            key = _hit_key(hit)
            if key not in fused:
                fused[key] = dict(hit)
                scores[key] = 0.0
            else:
                for field in ("semantic_score", "keyword_score", "score"):
                    if field in hit and field not in fused[key]:
                        fused[key][field] = hit[field]
            scores[key] += 1.0 / (rank_constant + rank)

    ordered = sorted(
        fused,
        key=lambda key: (-scores[key], _hit_key(fused[key])),
    )
    output: list[SearchHit] = []
    for key in ordered[:limit]:
        hit = dict(fused[key])
        hit["score"] = scores[key]
        output.append(hit)
    return output


class SentenceTransformerReranker:
    """Optional local cross-encoder reranker; the model loads on first use."""

    def __init__(self, model_name: str) -> None:
        if not model_name.strip():
            raise ValueError("model_name cannot be empty")
        self.model_name = model_name
        self._model: Any | None = None

    def _score_sync(
        self, query: str, candidates: Sequence[SearchHit]
    ) -> list[SearchHit]:
        if self._model is None:
            try:
                from sentence_transformers import CrossEncoder
            except ImportError as exc:
                raise RuntimeError(
                    "Install backend/requirements-reranker.txt to use the "
                    "optional cross-encoder reranker."
                ) from exc
            self._model = CrossEncoder(self.model_name)

        pairs = [(query, str(hit.get("text", ""))) for hit in candidates]
        scores = self._model.predict(pairs)
        ranked = [
            (float(score), index, dict(hit))
            for index, (score, hit) in enumerate(zip(scores, candidates, strict=True))
        ]
        ranked.sort(key=lambda item: (-item[0], item[1]))

        output: list[SearchHit] = []
        for score, _index, hit in ranked:
            hit["rerank_score"] = score
            output.append(hit)
        return output

    async def rerank(
        self, query: str, candidates: Sequence[SearchHit], top_k: int
    ) -> list[SearchHit]:
        if top_k < 1:
            raise ValueError("top_k must be positive")
        if not candidates:
            return []
        ranked = await asyncio.to_thread(self._score_sync, query, candidates)
        return ranked[:top_k]


async def rerank_candidates(
    query: str,
    candidates: Sequence[SearchHit],
    top_k: int,
    reranker: Reranker | None = None,
) -> list[SearchHit]:
    """Apply the injected reranker, or return the fused ranking unchanged."""
    if reranker is None:
        return list(candidates[:top_k])
    return await reranker.rerank(query, candidates, top_k)
