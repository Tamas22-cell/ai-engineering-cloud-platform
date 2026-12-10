# Hybrid RAG practice module

The existing semantic retrieval remains the default. The private RAG endpoint can opt into hybrid retrieval per request:

```json
{
  "question": "What does the report say about the battery test?",
  "top_k": 5,
  "retrieval_mode": "hybrid"
}
```

Hybrid mode runs the existing user-scoped vector search and a user-scoped lexical search, then merges their ranked results with reciprocal-rank fusion. PostgreSQL uses built-in full-text search; local/non-PostgreSQL development uses a small-corpus BM25 implementation. Searches are performed sequentially against the same async database session.

## Optional cross-encoder reranking

Fusion works without extra packages. To add a local second-stage cross-encoder, install the optional dependency from the backend folder:

```bash
python -m pip install -r requirements-reranker.txt
```

Then set this variable only in the environment where you want the model to run:

```text
RAG_RERANKER_MODEL=cross-encoder/ms-marco-MiniLM-L-6-v2
```

The model is loaded lazily and cached for the process. It may download model files on first use and consume CPU/GPU memory. Leave the variable unset to use vector + lexical fusion without model reranking. Do not enable it on a paid or production service until memory, latency, and cost are measured.

## Design

- Async provider interfaces are typed with `Protocol`; embedding, answer generation, and reranking can be injected.
- `retrieval_mode` is validated by the request schema; `semantic` remains backward compatible.
- User ownership filtering is retained in both retrieval paths.
- No database migration or new managed cloud service is required.
- The lexical PostgreSQL query currently computes full-text rank at query time; add and benchmark a suitable text-search index before using it with a large corpus.
