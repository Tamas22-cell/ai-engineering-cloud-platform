"""Optional offline CrossEncoder reranking of already owner-scoped candidates."""
import asyncio
import math
import os
from pathlib import Path
from threading import Lock

MAX_CANDIDATES = 40
_lock = Lock()
_model = None
_model_path = None


class NeuralRerankerUnavailable(RuntimeError):
    """No usable local reranker or worker is busy."""


def configured_path():
    value = os.getenv("RAG_NEURAL_RERANKER_PATH", "").strip()
    if not value:
        raise NeuralRerankerUnavailable("Local neural reranker is not configured")
    path = Path(value).expanduser()
    if not path.is_dir():
        raise NeuralRerankerUnavailable("Local neural reranker directory not found")
    return str(path.resolve())


def rank_candidates(question, rows, scores, top_k):
    """Pure ranking: one finite scalar per candidate; never create new sources."""
    scores = list(scores)
    if len(scores) != len(rows):
        raise ValueError("Invalid reranker score count")
    values = []
    for score in scores:
        # Reject vector-valued classification results and non-finite scores.
        if getattr(score, "ndim", 0) != 0 or isinstance(score, (list, tuple, bool, str)):
            raise ValueError("Reranker must return scalar scores")
        value = float(score)
        if not math.isfinite(value):
            raise ValueError("Non-finite reranker score")
        values.append(value)
    order = sorted(range(len(rows)), key=lambda i: (-values[i], i))
    return [{**rows[i], "rerank_score": values[i]} for i in order[:top_k]]


def _rank_sync(path, question, candidates, top_k):
    global _model, _model_path
    # Acquire inside the worker: cancelling an await cannot release a still-running model.
    if not _lock.acquire(blocking=False):
        raise NeuralRerankerUnavailable("Local neural reranker is busy")
    try:
        if _model is None or _model_path != path:
            from sentence_transformers import CrossEncoder
            model = CrossEncoder(path, device="cpu", local_files_only=True,
                                 trust_remote_code=False, max_length=512)
            _model, _model_path = model, path
        pairs = [(question[:4000], row["text"][:8000]) for row in candidates]
        scores = _model.predict(pairs, batch_size=8, show_progress_bar=False)
        return rank_candidates(question, candidates, scores, top_k)
    except NeuralRerankerUnavailable:
        raise
    except Exception:
        raise NeuralRerankerUnavailable("Local neural reranker failed") from None
    finally:
        _lock.release()


async def rerank_neural(question, rows, top_k):
    path = configured_path()
    if not rows:
        return []
    return await asyncio.to_thread(_rank_sync, path, question, rows[:MAX_CANDIDATES], top_k)
