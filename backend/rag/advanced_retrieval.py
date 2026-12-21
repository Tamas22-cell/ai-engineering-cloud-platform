"""Opt-in hybrid retrieval, lexical reranking and bounded chunk graph expansion."""
import re
from collections import Counter
from sqlalchemy import select, func
from models.document import Document
from models.document_chunk import DocumentChunk
from rag.persistent_search import search_stored_documents

from rag.neural_reranker import configured_path, rerank_neural

MODES = {"hybrid", "rerank", "graph", "neural"}
STOP = {"the", "and", "for", "what", "how", "with", "from", "this", "that", "are", "was", "van", "egy", "hogy", "milyen", "miért"}

def terms(value):
    return [t for t in re.findall(r"[^\W_]+(?:-[^\W_]+)*", value.casefold()) if len(t) >= 3 and t not in STOP]

def key(row):
    return (row["document_id"], row["page"], row["chunk"])

def lexical_score(question, value):
    q = set(terms(question))
    counts = Counter(terms(value))
    return sum(min(counts[t], 3) for t in q) / max(1, len(q))

def fuse(vector, lexical):
    scores, rows = {}, {}
    for ranking in (vector, lexical):
        for rank, row in enumerate(ranking, 1):
            k = key(row)
            rows[k] = row
            scores[k] = scores.get(k, 0) + 1 / (60 + rank)
    return [{**rows[k], "score": scores[k]} for k in sorted(scores, key=scores.get, reverse=True)]

def rerank(question, rows):
    return sorted(rows, key=lambda row: lexical_score(question, row["text"]), reverse=True)

def expand_graph(seeds, candidates, limit):
    """One-hop chunk graph: same-document adjacency or shared rare terms.
    Edges are heuristic associations, not extracted factual triples."""
    result = list(seeds[:max(1, limit // 2)])
    seen = {key(row) for row in result}
    vocabulary = {key(row): set(terms(row["text"])) for row in candidates + result}
    frequency = Counter(t for ts in vocabulary.values() for t in ts)
    def relation(row):
        best = 0
        for seed in result:
            adjacent = row["document_id"] == seed["document_id"] and (
                (row["page"] == seed["page"] and abs(row["chunk"] - seed["chunk"]) == 1)
                or abs(row["page"] - seed["page"]) == 1)
            shared = vocabulary[key(row)] & vocabulary[key(seed)]
            rare = sum(1 for t in shared if len(t) >= 5 and frequency[t] <= 4)
            best = max(best, 3 if adjacent else 0, rare if rare >= 2 else 0)
        return best
    neighbors = sorted(((relation(row), row) for row in candidates if key(row) not in seen), key=lambda x:x[0], reverse=True)
    for strength, row in neighbors:
        if strength <= 0 or len(result) >= limit:
            break
        if key(row) not in seen:
            result.append(row)
            seen.add(key(row))
    for row in seeds:
        if len(result) >= limit:
            break
        if key(row) not in seen:
            result.append(row)
            seen.add(key(row))
    return result

async def retrieve_advanced(db, user_id, question, query_embedding, top_k, mode):
    if not user_id or mode not in MODES or not 1 <= top_k <= 20:
        raise ValueError("Invalid advanced retrieval request")
    if mode == "neural":
        configured_path()  # Fail explicitly when disabled; do not silently substitute lexical ranking.
    vector = await search_stored_documents(db, user_id, query_embedding, min(20, top_k * 3))
    # Bound lexical candidates; all queries are owner-scoped. SQL LIKE values are bound.
    tokens = list(dict.fromkeys(terms(question)))[:12]
    base = select(DocumentChunk, Document.filename).join(Document, DocumentChunk.document_id == Document.id).where(Document.user_id == user_id)
    lexical = []
    if tokens:
        from sqlalchemy import or_, case
        predicates = [func.lower(DocumentChunk.text).contains(t, autoescape=True) for t in tokens]
        relevance = sum(case((predicate, 1), else_=0) for predicate in predicates)
        query = base.where(or_(*predicates)).order_by(relevance.desc(), DocumentChunk.id).limit(200)
        rows = (await db.execute(query)).all()
        lexical = [{"document_id": c.document_id, "source": filename, "page": c.page, "chunk": c.chunk_number, "text": c.text, "score": lexical_score(question,c.text)} for c, filename in rows]
        lexical.sort(key=lambda r:r["score"], reverse=True)
    ranked = fuse(vector, lexical[:60])
    if mode == "hybrid":
        return ranked[:top_k]
    if mode == "neural":
        return await rerank_neural(question, ranked, top_k)
    ranked = rerank(question, ranked)
    if mode == "rerank" or not ranked:
        return ranked[:top_k]
    doc_ids = list(dict.fromkeys(row["document_id"] for row in ranked[:top_k]))
    rows = (await db.execute(base.where(DocumentChunk.document_id.in_(doc_ids)).order_by(DocumentChunk.document_id, DocumentChunk.page, DocumentChunk.chunk_number).limit(200))).all()
    neighbors = [{"document_id": c.document_id, "source": filename, "page": c.page, "chunk": c.chunk_number, "text": c.text, "score": 0.0} for c, filename in rows]
    return expand_graph(ranked, ranked + neighbors, top_k)
