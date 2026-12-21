from datetime import datetime, timezone
from uuid import uuid4
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from core.database import get_db
from core.dependencies import get_current_user
from rag.persistent_qa import PersistentRAGQuestionAnswering
from rag.multi_agent import run_multi_agent_rag
from rag.neural_reranker import configured_path, NeuralRerankerUnavailable


router = APIRouter(prefix="/rag", tags=["RAG"])


class RAGAskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    top_k: int = Field(default=5, ge=1, le=20)
    retrieval_mode: Literal["vector", "hybrid", "rerank", "graph", "neural"] = "vector"


async def _record_usage(db: AsyncSession, user_id: str, usage: dict | None) -> None:
    """Persist measured completion usage; never fail a valid RAG response."""
    if not usage or not usage.get("model") or int(usage.get("total_tokens") or 0) <= 0:
        return

    try:
        await db.execute(text("""
            INSERT INTO llm_usage_events
                (id, user_id, provider, model, input_tokens, output_tokens, estimated_cost_usd, created_at)
            VALUES
                (:id, :user_id, 'openai', :model, :input_tokens, :output_tokens, :cost, :created_at)
        """), {
            "id": str(uuid4()),
            "user_id": user_id,
            "model": str(usage["model"])[:120],
            "input_tokens": int(usage.get("input_tokens") or 0),
            "output_tokens": int(usage.get("output_tokens") or 0),
            "cost": usage.get("estimated_cost_usd"),
            "created_at": datetime.now(timezone.utc),
        })
        await db.commit()
    except Exception:
        await db.rollback()
        # Usage persistence is best-effort and must not discard a valid answer.


@router.post("/ask")
async def ask_document(
    data: RAGAskRequest,
    user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        if data.retrieval_mode == "neural":
            configured_path()
        qa = PersistentRAGQuestionAnswering()
        result = await qa.ask(
            db=db,
            user_id=str(user.id),
            question=data.question,
            top_k=data.top_k,
            **({"retrieval_mode": data.retrieval_mode} if data.retrieval_mode != "vector" else {}),
        )
        await _record_usage(db, str(user.id), result.get("usage"))
        return result
    except NeuralRerankerUnavailable:
        raise HTTPException(status_code=503, detail="Local neural reranker unavailable; select another retrieval mode") from None
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="RAG service unavailable",
        ) from exc


@router.post("/multi-agent/ask")
async def ask_multi_agent_document(
    data: RAGAskRequest,
    user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        if data.retrieval_mode == "neural":
            configured_path()
        result = await run_multi_agent_rag(
            db=db,
            user_id=str(user.id),
            question=data.question,
            top_k=data.top_k,
            **({"retrieval_mode": data.retrieval_mode} if data.retrieval_mode != "vector" else {}),
        )
        await _record_usage(db, str(user.id), result.get("usage"))
        return result
    except NeuralRerankerUnavailable:
        raise HTTPException(status_code=503, detail="Local neural reranker unavailable; select another retrieval mode") from None
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Multi-agent RAG unavailable") from exc
