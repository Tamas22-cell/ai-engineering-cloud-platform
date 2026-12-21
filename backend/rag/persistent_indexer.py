import io

from pypdf import PdfReader

from rag.chunk_repository import save_document_chunks
from rag.embedding_service import EmbeddingService
from rag.text_splitter import split_document_pages
from rag.document_repository import get_user_document

MAX_PAGES = 500
MAX_EXTRACTED_CHARS = 500_000
MAX_CHUNKS = 1000
EMBEDDING_BATCH_SIZE = 32


async def index_stored_pdf(
    db,
    user_id: str,
    document_id: str,
    embedding_service=None,
) -> int:
    """Index a stored PDF belonging to the authenticated user."""

    document = await get_user_document(
        db, user_id, document_id
    )

    if document is None:
        raise ValueError("Document not found")

    reader = PdfReader(io.BytesIO(document.file_data))

    if len(reader.pages) > MAX_PAGES:
        raise ValueError("PDF exceeds indexing page limit")
    pages = []
    total_chars = 0

    for number, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        total_chars += len(text)
        if total_chars > MAX_EXTRACTED_CHARS:
            raise ValueError("PDF exceeds extracted text limit")

        if text:
            pages.append({
                "source": document.filename,
                "page": number,
                "text": text,
            })

    chunks = split_document_pages(pages)

    if not chunks:
        raise ValueError("PDF contains no extractable text")
    if len(chunks) > MAX_CHUNKS:
        raise ValueError("PDF exceeds indexing chunk limit")

    service = (
        embedding_service
        if embedding_service is not None
        else EmbeddingService()
    )

    embeddings = []
    for offset in range(0, len(chunks), EMBEDDING_BATCH_SIZE):
        batch = chunks[offset:offset + EMBEDDING_BATCH_SIZE]
        vectors = await service.embed_texts([chunk["text"] for chunk in batch])
        if not isinstance(vectors, list) or len(vectors) != len(batch):
            raise ValueError("Invalid embedding batch size")
        embeddings.extend(vectors)

    return await save_document_chunks(
        db=db,
        user_id=user_id,
        document_id=document_id,
        chunks=chunks,
        embeddings=embeddings,
    )
