from sqlalchemy import delete, select, text
import json
from sqlalchemy.ext.asyncio import AsyncSession

from models.document import Document
from models.document_chunk import DocumentChunk
from rag.vector_validation import PGVECTOR_DIMENSIONS, validate_vector


async def save_document_chunks(
    db: AsyncSession,
    user_id: str,
    document_id: str,
    chunks: list[dict],
    embeddings: list[list[float]],
) -> int:
    """Replace chunks only for a document owned by the user."""

    if not chunks or len(chunks) != len(embeddings):
        raise ValueError("Nonempty chunk and embedding counts must match")

    # Validate the complete replacement before acquiring locks or deleting data.
    postgres = isinstance(db, AsyncSession) and db.get_bind().dialect.name == "postgresql"
    positions = set()
    normalized = []
    dimensions = PGVECTOR_DIMENSIONS if postgres else None
    for chunk, embedding in zip(chunks, embeddings):
        if (not isinstance(chunk, dict)
                or type(chunk.get("page")) is not int or chunk["page"] < 1
                or type(chunk.get("chunk")) is not int or chunk["chunk"] < 1
                or not isinstance(chunk.get("text"), str) or not chunk["text"].strip()):
            raise ValueError("Invalid document chunk")
        position = (chunk["page"], chunk["chunk"])
        if position in positions:
            raise ValueError("Duplicate chunk position")
        positions.add(position)
        numeric = validate_vector(embedding, dimensions)
        if dimensions is None:
            dimensions = len(numeric)
        normalized.append(numeric)
    embeddings = normalized

    result = await db.execute(
        select(Document.id).where(
            Document.id == document_id,
            Document.user_id == user_id,
        ).with_for_update()
    )

    if result.scalar_one_or_none() is None:
        raise ValueError("Document not found")

    try:
        await db.execute(
            delete(DocumentChunk).where(
                DocumentChunk.document_id == document_id
            )
        )

        for chunk, embedding in zip(chunks, embeddings):
            db.add(
                DocumentChunk(
                    document_id=document_id,
                    page=chunk["page"],
                    chunk_number=chunk["chunk"],
                    text=chunk["text"],
                    embedding=embedding,
                )
            )

        # Keep the existing JSON representation for backwards compatibility.
        # On PostgreSQL, also populate the indexed native vector column.
        if postgres:
            await db.flush()
            for chunk, embedding in zip(chunks, embeddings):
                await db.execute(text('''
                    UPDATE document_chunks
                    SET embedding_vector = CAST(:vector AS vector(1536))
                    WHERE document_id = :document_id
                      AND page = :page AND chunk_number = :chunk_number
                '''), {
                    'vector': json.dumps(embedding, allow_nan=False),
                    'document_id': document_id,
                    'page': chunk['page'],
                    'chunk_number': chunk['chunk'],
                })
        await db.commit()
    except BaseException:
        # Also roll back on cooperative cancellation during replacement.
        await db.rollback()
        raise

    return len(chunks)
