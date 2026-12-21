"""Real API security integration on disposable CI PostgreSQL and Redis only."""
import asyncio
import hashlib
import io
import json
import os
from pathlib import Path
import runpy
from uuid import uuid4

# Reuse the already verified service identity/localhost opt-in guard.
guard = runpy.run_path(str(Path(__file__).with_name("test-ci-dependency-recovery.py")))


async def exercise():
    from httpx import ASGITransport, AsyncClient
    from pypdf import PdfWriter
    from sqlalchemy import delete, select
    import jwt
    from core.config import settings
    from core.database import AsyncSessionLocal, engine
    from core.sessions import revoke_refresh_token
    from models.user import User
    from models.document import Document
    from models.audit_log import AuditLog
    from main import app

    assert settings.database_url == guard["EXPECTED_DB"]
    assert settings.redis_url == guard["EXPECTED_REDIS"]
    assert not app.dependency_overrides
    assert not os.getenv("ONE_TIME_DEVELOPER_CONFIRM")
    assert not os.getenv("ONE_TIME_ADMIN_CONFIRM")
    suffix = uuid4().hex
    emails = [f"ci-api-{suffix}-{i}@example.invalid" for i in (1, 2)]
    password = uuid4().hex
    tracked_jtis = set()
    checks = {}
    # Use a unique documentation-range address for isolated rate-limit keys.
    fixture_ip = "2001:db8:" + ":".join(suffix[i:i+4] for i in range(0, 24, 4))
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    stream = io.BytesIO()
    writer.write(stream)
    pdf = stream.getvalue()

    def bearer(token):
        return {"Authorization": "Bearer " + token}

    def remember(tokens):
        claims = jwt.decode(tokens["refresh_token"], settings.secret_key, algorithms=[settings.algorithm])
        tracked_jtis.add(claims["jti"])
        return tokens

    async def expect(client, method, path, status, **kwargs):
        response = await asyncio.wait_for(client.request(method, path, **kwargs), timeout=15)
        assert response.status_code == status, (method, path, response.status_code, status)
        assert response.headers["cache-control"] == "no-store"
        assert response.headers["x-request-id"]
        return response

    try:
        # Exercise the actual full ASGI middleware and API router stack.
        # ASGITransport does not run lifespan, so no remote exporter or bootstrap.
        async with AsyncClient(transport=ASGITransport(app=app, client=(fixture_ip, 12345)), base_url="http://ci-api") as client:
            accounts = []
            for email in emails:
                response = await expect(client, "POST", "/auth/register", 201, json={"email":email,"password":password})
                account = response.json()
                assert account["email"] == email and account["role"] == "viewer"
                assert not {"password", "hashed_password", "access_token"} & account.keys()
                accounts.append(account)
            uid_a, uid_b = [a["id"] for a in accounts]
            assert uid_a != uid_b
            await expect(client, "POST", "/auth/register", 409, json={"email":emails[0],"password":password})
            limited = await expect(client, "POST", "/auth/register", 429, json={"email":emails[0],"password":password})
            assert int(limited.headers["retry-after"]) > 0
            checks["registration_and_rate_limit"] = True

            await expect(client, "POST", "/auth/login", 401, json={"email":emails[0],"password":"incorrect-fixture"})
            a = remember((await expect(client,"POST","/auth/login",200,json={"email":emails[0],"password":password})).json())
            b = remember((await expect(client,"POST","/auth/login",200,json={"email":emails[1],"password":password})).json())
            ah, bh = bearer(a["access_token"]), bearer(b["access_token"])
            await expect(client,"GET","/auth/me",401)
            await expect(client,"GET","/auth/me",401,headers=bearer(a["refresh_token"]))
            assert (await expect(client,"GET","/auth/me",200,headers=ah)).json()["id"] == uid_a
            assert (await expect(client,"GET","/auth/me",200,headers=bh)).json()["id"] == uid_b
            checks["authentication_and_token_type"] = True

            await expect(client,"GET","/admin/dashboard",403,headers=ah)
            await expect(client,"GET","/admin/audit-logs",403,headers=ah)
            await expect(client,"GET","/agent/metrics/admin",403,headers=ah)
            async with AsyncSessionLocal() as db:
                row = await db.get(User, uid_b)
                row.role = "admin"  # Privileged CI fixture setup, not an API role change.
                await db.commit()
            assert (await expect(client,"GET","/admin/dashboard",200,headers=bh)).json()["role"] == "admin"
            await expect(client,"GET","/agent/metrics/admin",200,headers=bh)
            checks["rbac_real_database_roles"] = True

            await expect(client,"POST","/rag/upload",401,files={"file":("fixture.pdf",pdf,"application/pdf")})
            uploads = []
            for headers, name in [(ah,"fixture-a.pdf"),(bh,"fixture-b.pdf")]:
                result = await expect(client,"POST","/rag/upload",201,headers=headers,files={"file":(name,pdf,"application/pdf")})
                assert result.json()["pages"] == 1
                uploads.append(result.json()["document_id"])
            da, dbid = uploads
            for headers, own in [(ah,da),(bh,dbid)]:
                result = (await expect(client,"GET","/rag/documents",200,headers=headers)).json()
                assert result["count"] == 1
                assert [d["id"] for d in result["documents"]] == [own]
                assert "file_data" not in result["documents"][0]
            await expect(client,"DELETE",f"/rag/documents/{dbid}",404,headers=ah)
            await expect(client,"DELETE",f"/rag/documents/{da}",404,headers=bh)
            async with AsyncSessionLocal() as db:
                row = await db.get(Document, da)
                assert row.user_id == uid_a and row.sha256 == hashlib.sha256(pdf).hexdigest()
                assert row.file_data == pdf
                assert await db.get(Document, dbid) is not None
            await expect(client,"DELETE",f"/rag/documents/{da}",204,headers=ah)
            assert (await expect(client,"GET","/rag/documents",200,headers=ah)).json()["count"] == 0
            assert (await expect(client,"GET","/rag/documents",200,headers=bh)).json()["count"] == 1
            checks["pdf_ownership_and_admin_isolation"] = True

            # Foreign refresh tokens cannot be revoked by another account.
            await expect(client,"POST","/auth/logout",401,headers=bh,json={"refresh_token":a["refresh_token"]})
            async def rotate():
                return await asyncio.wait_for(client.post("/auth/refresh",json={"refresh_token":a["refresh_token"]}),timeout=15)
            results = await asyncio.gather(rotate(),rotate())
            assert sorted(r.status_code for r in results) == [200,401]
            rotated = remember(next(r.json() for r in results if r.status_code == 200))
            await expect(client,"POST","/auth/refresh",401,json={"refresh_token":a["refresh_token"]})
            await expect(client,"POST","/auth/logout",200,headers=bearer(rotated["access_token"]),json={"refresh_token":rotated["refresh_token"]})
            await expect(client,"POST","/auth/refresh",401,json={"refresh_token":rotated["refresh_token"]})
            checks["concurrent_refresh_and_logout_revocation"] = True

            async with AsyncSessionLocal() as db:
                row = await db.get(User, uid_a)
                row.is_active = False
                await db.commit()
            await expect(client,"GET","/auth/me",401,headers=bearer(rotated["access_token"]))
            await expect(client,"POST","/auth/login",403,json={"email":emails[0],"password":password})
            checks["inactive_account_rejection"] = True
            async with AsyncSessionLocal() as db:
                events = (await db.execute(select(AuditLog.event_type).where(AuditLog.user_id == uid_a))).scalars().all()
                assert {"login_failed","login_success","rbac_access_denied","token_refresh_success","logout_success","login_disabled"} <= set(events)
            checks["persisted_security_audit"] = True
    finally:
        try:
            for jti in tracked_jtis:
                await revoke_refresh_token(jti)
            async with AsyncSessionLocal() as db:
                ids = select(User.id).where(User.email.in_(emails))
                await db.execute(delete(Document).where(Document.user_id.in_(ids)))
                await db.execute(delete(AuditLog).where(AuditLog.user_id.in_(ids)))
                await db.execute(delete(User).where(User.email.in_(emails)))
                await db.commit()
        finally:
            await engine.dispose()
    evidence = {"status":"passed","scope":"disposable_ci_services","production_verified":False,"checks":checks}
    Path("api-security-integration-results.json").write_text(json.dumps(evidence,indent=2),encoding="utf-8")
    print(json.dumps(evidence,indent=2))


if __name__ == "__main__":
    guard["require_ci_services"]()
    asyncio.run(exercise())
