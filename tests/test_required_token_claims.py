"""Authentication contract tests using locally issued test tokens only."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import jwt
import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from api import auth
from core import sessions
from core.config import settings
from core.dependencies import get_current_user
from core.security import create_access_token, create_refresh_token
from schemas.auth import RefreshTokenRequest


def issue_test_token(kind, missing=None):
    claims = {
        "sub": "test-user",
        "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        "type": kind,
    }
    if kind == "refresh":
        claims["jti"] = str(uuid4())
    if missing:
        claims.pop(missing)
    return jwt.encode(claims, settings.secret_key, algorithm=settings.algorithm)


@pytest.mark.asyncio
@pytest.mark.parametrize("missing", ["exp", "sub", "type"])
async def test_access_requires_claims_before_database_access(missing):
    db = AsyncMock()
    credentials = HTTPAuthorizationCredentials(
        scheme="Bearer", credentials=issue_test_token("access", missing)
    )
    with pytest.raises(HTTPException) as exc:
        await get_current_user(credentials, db)
    assert exc.value.status_code == 401
    assert exc.value.headers["WWW-Authenticate"] == "Bearer"
    db.execute.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("missing", ["exp", "sub", "type", "jti"])
async def test_refresh_requires_claims_before_session_consumption(missing):
    db = AsyncMock()
    with patch.object(auth, "consume_refresh_token", new_callable=AsyncMock) as consume:
        with pytest.raises(HTTPException) as exc:
            await auth.refresh_access_token(
                RefreshTokenRequest(refresh_token=issue_test_token("refresh", missing)), db
            )
    assert exc.value.status_code == 401
    consume.assert_not_awaited()
    db.execute.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("missing", ["exp", "sub", "type", "jti"])
async def test_logout_requires_claims_before_revocation(missing):
    with patch.object(auth, "revoke_refresh_token", new_callable=AsyncMock) as revoke:
        with pytest.raises(HTTPException) as exc:
            await auth.logout(
                RefreshTokenRequest(refresh_token=issue_test_token("refresh", missing)),
                SimpleNamespace(id="test-user"),
            )
    assert exc.value.status_code == 401
    revoke.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("missing", ["exp", "sub", "type", "jti"])
@pytest.mark.parametrize("operation", ["save_refresh_token", "is_refresh_token_active", "consume_refresh_token"])
async def test_session_helpers_require_claims_before_redis(operation, missing):
    token = issue_test_token("refresh", missing)
    with patch.object(sessions.redis, "from_url") as connect:
        if operation == "save_refresh_token":
            with pytest.raises(jwt.InvalidTokenError):
                await sessions.save_refresh_token(token)
        else:
            assert await getattr(sessions, operation)(token) is False
    connect.assert_not_called()


def test_access_token_serializes_uuid_subject():
    user_id = uuid4()
    token = create_access_token(user_id)
    payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
    assert payload["sub"] == str(user_id)


@pytest.mark.asyncio
async def test_valid_access_token_returns_active_user():
    user = SimpleNamespace(id="test-user", is_active=True)
    result = MagicMock()
    result.scalar_one_or_none.return_value = user
    db = AsyncMock()
    db.execute.return_value = result
    credentials = HTTPAuthorizationCredentials(
        scheme="Bearer", credentials=create_access_token(user.id)
    )
    assert await get_current_user(credentials, db) is user


@pytest.mark.asyncio
async def test_valid_refresh_rotates_session():
    user = SimpleNamespace(id="test-user", is_active=True)
    result = MagicMock()
    result.scalar_one_or_none.return_value = user
    db = AsyncMock()
    db.execute.return_value = result
    token = create_refresh_token(user.id)
    with (
        patch.object(auth, "consume_refresh_token", new_callable=AsyncMock, return_value=True),
        patch.object(auth, "revoke_refresh_token", new_callable=AsyncMock),
        patch.object(auth, "save_refresh_token", new_callable=AsyncMock) as save,
        patch.object(auth, "save_audit_event", new_callable=AsyncMock),
    ):
        response = await auth.refresh_access_token(RefreshTokenRequest(refresh_token=token), db)
    assert response.refresh_token != token
    save.assert_awaited_once_with(response.refresh_token)
    payload = jwt.decode(response.access_token, settings.secret_key, algorithms=[settings.algorithm])
    assert payload["sub"] == user.id


@pytest.mark.asyncio
async def test_valid_session_storage_uses_expiry_and_getdel():
    token = create_refresh_token("test-user")
    payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
    client = AsyncMock()
    client.execute_command.side_effect = ["test-user", None]
    with patch.object(sessions.redis, "from_url", return_value=client):
        await sessions.save_refresh_token(token)
        assert await sessions.consume_refresh_token(token) is True
        assert await sessions.consume_refresh_token(token) is False
    args, kwargs = client.set.await_args
    assert args == (f"refresh_token:{payload['jti']}", "test-user")
    assert 0 < kwargs["ex"] <= 7 * 24 * 60 * 60
    client.execute_command.assert_awaited_with("GETDEL", f"refresh_token:{payload['jti']}")
    assert client.aclose.await_count == 3
