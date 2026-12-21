from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock
import jwt
import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from core.config import settings
from core.dependencies import get_current_user
from core.security import create_access_token, create_refresh_token


@pytest.mark.asyncio
async def test_expired_access_token_rejected_without_db_query():
    expired = jwt.encode(
        {"sub": "test-id", "type": "access", "exp": datetime.now(timezone.utc) - timedelta(minutes=1)},
        settings.secret_key,
        algorithm=settings.algorithm,
    )
    db = AsyncMock()
    with pytest.raises(HTTPException) as exc:
        await get_current_user(HTTPAuthorizationCredentials(scheme="Bearer", credentials=expired), db)
    assert exc.value.status_code == 401
    db.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_refresh_token_cannot_access_protected_endpoint():
    db = AsyncMock()
    token = create_refresh_token("test-id")
    with pytest.raises(HTTPException) as exc:
        await get_current_user(HTTPAuthorizationCredentials(scheme="Bearer", credentials=token), db)
    assert exc.value.status_code == 401
    db.execute.assert_not_awaited()


def test_new_access_token_has_access_type_and_expiry():
    token = create_access_token("test-id")
    payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
    assert payload["type"] == "access"
    assert payload["sub"] == "test-id"
    assert payload["exp"] > datetime.now(timezone.utc).timestamp()


@pytest.mark.asyncio
@pytest.mark.parametrize("claims",[
    {"sub":" "}, {"sub":"x"*37}, {"sub":"bad\x00id"},
    {"exp":{}}, {"exp":[]}, {"exp":"9999999999"},
    {"exp":True}, {"type":"refresh"}, {"sub":123},
])
async def test_malformed_signed_access_claims_rejected_before_db(claims):
    payload = {"sub":"fixture", "type":"access", "exp":int(datetime.now(timezone.utc).timestamp())+300}
    payload.update(claims)
    token = jwt.encode(payload,settings.secret_key,algorithm=settings.algorithm)
    db = AsyncMock()
    with pytest.raises(HTTPException) as exc:
        await get_current_user(HTTPAuthorizationCredentials(scheme="Bearer",credentials=token),db)
    assert exc.value.status_code == 401
    db.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_oversized_access_token_rejected_before_db():
    db = AsyncMock()
    with pytest.raises(HTTPException) as exc:
        await get_current_user(HTTPAuthorizationCredentials(scheme="Bearer",credentials="x"*4097),db)
    assert exc.value.status_code == 401
    db.execute.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("jti",["not-a-uuid","x"*37,"",None,123])
async def test_invalid_refresh_identifier_rejected_without_redis(monkeypatch,jti):
    from core import sessions
    from unittest.mock import Mock
    connect = Mock()
    monkeypatch.setattr(sessions.redis,"from_url",connect)
    token = jwt.encode({"sub":"fixture","type":"refresh","jti":jti,
                        "exp":int(datetime.now(timezone.utc).timestamp())+300},
                       settings.secret_key,algorithm=settings.algorithm)
    assert not await sessions.consume_refresh_token(token)
    assert not await sessions.is_refresh_token_active(token)
    with pytest.raises(jwt.exceptions.InvalidTokenError):
        await sessions.save_refresh_token(token)
    connect.assert_not_called()


@pytest.mark.parametrize("model,values",[
    ("UserLogin",{"email":"x"*321,"password":"valid"}),
    ("UserLogin",{"email":"fixture@example.invalid","password":"x"*1025}),
    ("RefreshTokenRequest",{"refresh_token":"x"*4097}),
    ("RefreshTokenRequest",{"refresh_token":""}),
])
def test_auth_input_bounds(model,values):
    from schemas import auth
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        getattr(auth,model)(**values)


def test_current_issued_token_contract_is_preserved():
    from core.security import decode_auth_token
    assert decode_auth_token(create_access_token("test-id"),"access")["sub"] == "test-id"
    assert decode_auth_token(create_refresh_token("test-id"),"refresh")["sub"] == "test-id"
