import logging
import os

from core.audit import save_audit_event
from core.audit import record_audit_event
from core.dependencies import get_current_user
from core.sessions import consume_refresh_token
from core.sessions import is_refresh_token_active, revoke_refresh_token
from schemas.auth import RefreshTokenRequest
from jwt.exceptions import InvalidTokenError as JWTError
from core.sessions import save_refresh_token
from core.security import create_refresh_token
from core.rate_limit import rate_limit
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from core.database import get_db
from core.security import hash_password
from models.user import User
from schemas.auth import UserRegister, UserResponse

router = APIRouter(prefix='/auth', tags=['auth'])


@router.post('/register', response_model=UserResponse, status_code=status.HTTP_201_CREATED, dependencies=[Depends(rate_limit(3))])
async def register(data: UserRegister, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.email == data.email))
    if result.scalar_one_or_none() is not None:
        raise HTTPException(status_code=409, detail='Email already registered')

    user = User(email=data.email, hashed_password=hash_password(data.password))
    db.add(user)
    try:
        await db.commit()
        await db.refresh(user)
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=409, detail='Email already registered')
    return user


from schemas.auth import UserLogin, TokenResponse
from core.security import verify_password, create_access_token


@router.post('/login', response_model=TokenResponse, dependencies=[Depends(rate_limit(5))])
async def login(data: UserLogin, db: AsyncSession = Depends(get_db)):
    email = data.email.strip().lower()
    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()
    if user is None or not verify_password(data.password, user.hashed_password):
        await save_audit_event(
            event_type="login_failed",
            user_id=str(user.id) if user else None,
        )
        raise HTTPException(status_code=401, detail='Invalid email or password')
    if not user.is_active:
        await save_audit_event(
            event_type="login_disabled",
            user_id=str(user.id),
        )
        raise HTTPException(status_code=403, detail='Account disabled')
    # Opt-in, email-scoped promotion only after successful password verification.
    # Never allow this path to assign admin privileges.
    promotion_email = os.getenv("ONE_TIME_DEVELOPER_EMAIL", "").strip().lower()
    promotion_confirmed = os.getenv("ONE_TIME_DEVELOPER_CONFIRM", "") == "YES"
    if promotion_confirmed and promotion_email and email == promotion_email and user.role == "viewer":
        user.role = "developer"
        await db.commit()
        await db.refresh(user)
        await save_audit_event(event_type="developer_role_granted_after_login", user_id=str(user.id))
    token = create_access_token(user.id)
    refresh_token = create_refresh_token(user.id)
    await save_refresh_token(refresh_token)
    await save_audit_event(
        event_type="login_success",
        user_id=str(user.id),
    )
    return TokenResponse(
        access_token=token,
        refresh_token=refresh_token,
    )
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import jwt
from jwt.exceptions import InvalidTokenError as JWTError
from core.config import settings

bearer_scheme = HTTPBearer()


@router.get('/me', response_model=UserResponse)
async def read_current_user(
    user: User = Depends(get_current_user),
):
    return user


@router.post("/refresh", response_model=TokenResponse)
async def refresh_access_token(
    data: RefreshTokenRequest,
    db: AsyncSession = Depends(get_db),
):
    try:
        payload = jwt.decode(
            data.refresh_token,
            settings.secret_key,
            algorithms=[settings.algorithm],
            options={"require": ["exp", "sub", "type", "jti"]},
        )
        if payload.get("type") != "refresh":
            raise JWTError("Invalid token type")

        user_id = payload.get("sub")
        jti = payload.get("jti")
        if not user_id or not jti:
            raise JWTError("Missing token claims")
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid refresh token")

    if not await consume_refresh_token(data.refresh_token):
        raise HTTPException(status_code=401, detail="Refresh token revoked or already used")

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="Account unavailable")

    await revoke_refresh_token(jti)

    new_refresh = create_refresh_token(user.id)
    await save_refresh_token(new_refresh)
    await save_audit_event(
        event_type="token_refresh_success",
        user_id=str(user.id),
    )

    return TokenResponse(
        access_token=create_access_token(user.id),
        refresh_token=new_refresh,
    )


@router.post("/logout")
async def logout(
    data: RefreshTokenRequest,
    user: User = Depends(get_current_user),
):
    try:
        payload = jwt.decode(
            data.refresh_token,
            settings.secret_key,
            algorithms=[settings.algorithm],
            options={"require": ["exp", "sub", "type", "jti"]},
        )

        if (
            payload.get("type") != "refresh"
            or not payload.get("jti")
            or payload.get("sub") != str(user.id)
        ):
            raise JWTError("Invalid refresh token")

    except JWTError:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired refresh token",
        )

    jti = payload.get("jti")
    if not jti:
        raise HTTPException(status_code=401, detail="Invalid refresh token")

    await revoke_refresh_token(jti)
    try:
        await save_audit_event(
            event_type="logout_success",
            user_id=str(user.id),
        )
    except Exception as exc:
        logging.getLogger(__name__).error("audit write failed: logout_success error_type=%s", type(exc).__name__)
    return {"message": "Logged out successfully"}

