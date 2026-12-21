"""Provider-free pgvector retrieval and transactional replacement integration."""
import asyncio
import hashlib
import json
import math
from pathlib import Path
import runpy
from uuid import uuid4

guard = runpy.run_path(str(Path(__file__).with_name("test-ci-dependency-recovery.py")))


def vector(x, y):
    return [float(x), float(y)] + [0.0] * 1534


def chunk(position, content):
    return {"page": 1, "chunk": position, "text": content}


async def exercise():
    from sqlalchemy import delete, select, text
    from core.config import settings
    from core.database import AsyncSessionLocal, engine
    from models.user import User
    from models.document import Document
    from models.document_chunk import DocumentChunk
    from rag.chunk_repository import save_document_chunks
    from rag.persistent_search import search_stored_documents
    from rag.advanced_retrieval import retrieve_advanced

    assert settings.database_url == guard["EXPECTED_DB"]
    ua, ub, da, dbid = [str(uuid4()) for _ in range(4)]
    checks = {}
    payload = b"synthetic vector fixture"
    chunks = [chunk(1, "Battery passport traceability"), chunk(2, "Battery passport recycling")]
    vectors = [vector(0.8, 0.6), vector(0, 1)]
    try:
        async with AsyncSessionLocal() as db:
            db.add_all([User(id=uid, email=f"ci-vector-{uid}@example.invalid", hashed_password="not-a-login", role="viewer") for uid in (ua, ub)])
            await db.flush()
            db.add_all([Document(id=did, user_id=uid, filename=name, content_type="application/pdf", file_size=len(payload), sha256=hashlib.sha256(payload).hexdigest(), file_data=payload) for uid,did,name in [(ua,da,"fixture-a.pdf"),(ub,dbid,"fixture-b.pdf")]])
            await db.commit()
            assert await save_document_chunks(db,ua,da,chunks,vectors) == 2
            assert await save_document_chunks(db,ub,dbid,[chunk(1,"Battery passport foreign private")],[vector(1,0)]) == 1
            rows = (await db.execute(text("SELECT vector_dims(embedding_vector), json_array_length(embedding) FROM document_chunks WHERE document_id = :id"),{"id":da})).all()
            assert sorted(tuple(r) for r in rows) == [(1536,1536),(1536,1536)]
            checks["native_vector_storage"] = True

            hits = await search_stored_documents(db,ua,vector(1,0),top_k=2)
            assert [r["chunk"] for r in hits] == [1,2]
            assert all(r["document_id"] == da for r in hits)
            assert math.isclose(hits[0]["score"],0.8,abs_tol=1e-6)
            assert math.isclose(hits[1]["score"],0.0,abs_tol=1e-6)
            assert len(await search_stored_documents(db,ua,vector(1,0),top_k=1)) == 1
            assert (await search_stored_documents(db,ub,vector(1,0)))[0]["document_id"] == dbid
            assert await search_stored_documents(db,str(uuid4()),vector(1,0)) == []
            checks["native_cosine_ranking_and_tenant_scope"] = True

            for mode in ("hybrid","rerank","graph"):
                results = await retrieve_advanced(db,ua,"Battery passport traceability",vector(1,0),2,mode)
                assert results and len(results) <= 2
                assert all(r["document_id"] == da and "foreign private" not in r["text"] for r in results)
                assert len({(r["document_id"],r["page"],r["chunk"]) for r in results}) == len(results)
                checks["tenant_scoped_" + mode] = True
            await db.rollback()

            for owner, invalid_vectors in [(ub,vectors),(ua,[vector(1,0),[0.0]*1536])]:
                try:
                    await save_document_chunks(db,owner,da,chunks,invalid_vectors)
                except ValueError:
                    await db.rollback()
                else:
                    raise AssertionError("Invalid replacement was accepted")
            assert [r["text"] for r in await search_stored_documents(db,ua,vector(1,0),2)] == [c["text"] for c in chunks]
            checks["invalid_replacement_preserves_old_index"] = True
            await db.rollback()

        # Verify that a real row lock serializes independent replacement sessions.
        async with AsyncSessionLocal() as writer, AsyncSessionLocal() as reader:
            await writer.execute(select(Document.id).where(Document.id == da).with_for_update())
            task = asyncio.create_task(save_document_chunks(reader,ua,da,[chunk(1,"Replacement only")],[vector(1,0)]))
            try:
                await asyncio.sleep(0.2)
                assert not task.done(), "Replacement must wait on the owning document lock"
                await writer.commit()
                assert await asyncio.wait_for(task,timeout=10) == 1
            finally:
                if not task.done():
                    task.cancel()
                    await asyncio.gather(task,return_exceptions=True)
                await writer.rollback()
                await reader.rollback()
        async with AsyncSessionLocal() as db:
            hits = await search_stored_documents(db,ua,vector(1,0),2)
            assert len(hits) == 1 and hits[0]["text"] == "Replacement only"
            assert (await search_stored_documents(db,ub,vector(1,0)))[0]["text"] == "Battery passport foreign private"
            checks["serialized_replacement_and_foreign_index_unchanged"] = True

            # Force an actual database write failure after deletion via a
            # temporary session-local trigger. No application code is mocked.
            await db.rollback()
            await db.execute(text("CREATE FUNCTION pg_temp.ci_reject_chunk() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'synthetic replacement rejection'; END; $$"))
            await db.execute(text("CREATE TRIGGER ci_reject_chunk BEFORE INSERT ON document_chunks FOR EACH ROW WHEN (NEW.document_id = '" + da + "') EXECUTE FUNCTION pg_temp.ci_reject_chunk()"))
            from sqlalchemy.exc import DBAPIError
            # Keep trigger DDL inside the replacement transaction so its
            # rollback also removes the test trigger and restores old rows.
            try:
                await save_document_chunks(db,ua,da,[chunk(1,"Must not persist")],[vector(1,0)])
            except DBAPIError:
                pass
            else:
                raise AssertionError("Expected injected database rejection")
            hits = await search_stored_documents(db,ua,vector(1,0),2)
            assert len(hits) == 1 and hits[0]["text"] == "Replacement only"
            checks["real_database_failure_rolls_back_replacement"] = True
    finally:
        try:
            async with AsyncSessionLocal() as db:
                await db.execute(delete(DocumentChunk).where(DocumentChunk.document_id.in_([da,dbid])))
                await db.execute(delete(Document).where(Document.id.in_([da,dbid])))
                await db.execute(delete(User).where(User.id.in_([ua,ub])))
                await db.commit()
        finally:
            await engine.dispose()
    evidence = {"status":"passed","scope":"disposable_ci_services","embedding_provider":"synthetic_vectors","production_verified":False,"checks":checks}
    Path("pgvector-integration-results.json").write_text(json.dumps(evidence,indent=2),encoding="utf-8")
    print(json.dumps(evidence,indent=2))


if __name__ == "__main__":
    guard["require_ci_services"]()
    asyncio.run(exercise())
