import httpx
from openai import AsyncOpenAI

from core.config import settings


from rag.vector_validation import PGVECTOR_DIMENSIONS, validate_vector


class EmbeddingService:
    def __init__(self, client: AsyncOpenAI | None = None):
        self.client = client
        self.provider = "openai" if client is not None else settings.embedding_provider.lower()

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []

        if any(not isinstance(text, str) or not text.strip() for text in texts):
            raise ValueError("Embedding input must contain non-empty strings")

        if self.provider == "ollama":
            async with httpx.AsyncClient(timeout=60.0) as client:
                response = await client.post(
                    f"{settings.ollama_base_url.rstrip('/')}/api/embed",
                    json={
                        "model": settings.ollama_embedding_model,
                        "input": texts,
                    },
                )
                response.raise_for_status()
                payload = response.json()
            vectors = payload.get("embeddings")
            if not isinstance(vectors, list) or len(vectors) != len(texts):
                raise ValueError("Unexpected number of Ollama embeddings")

            normalized = []
            for vector in vectors:
                numeric = validate_vector(vector, len(vectors[0]) if isinstance(vectors[0], list) else None)
                # Keep compatibility with the existing vector(1536) column.
                # Zero-padding preserves cosine similarity for equal-sized vectors.
                normalized.append(numeric + [0.0] * (PGVECTOR_DIMENSIONS - len(numeric)))
            return normalized

        if self.provider != "openai":
            raise ValueError("Unsupported embedding provider")
        api_key = settings.openai_api_key
        if not api_key and self.client is None:
            raise RuntimeError("OPENAI_API_KEY is required for OpenAI embeddings")
        client = self.client or AsyncOpenAI(api_key=api_key, max_retries=2, timeout=20.0)
        response = await client.embeddings.create(
            model="text-embedding-3-small",
            input=texts,
        )

        if len(response.data) != len(texts):
            raise ValueError("Unexpected number of embeddings returned")

        indices = [item.index for item in response.data]
        if any(type(index) is not int for index in indices) or sorted(indices) != list(range(len(texts))):
            raise ValueError("Invalid embedding response indices")
        return [
            validate_vector(item.embedding, PGVECTOR_DIMENSIONS)
            for item in sorted(response.data, key=lambda item: item.index)
        ]
