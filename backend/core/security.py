from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError, InvalidHashError

password_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return password_hasher.verify(hashed_password, plain_password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


from datetime import datetime, timedelta, timezone
import jwt
from jwt.exceptions import InvalidTokenError
from uuid import UUID
from core.config import settings

MAX_TOKEN_LENGTH = 4096


def create_access_token(user_id: str) -> str:
    expires = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_expire_minutes)
    payload = {'sub': str(user_id), 'exp': expires, 'type': 'access'}
    return jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)


def create_refresh_token(user_id: str) -> str:
    from uuid import uuid4

    expires = datetime.now(timezone.utc) + timedelta(days=7)
    payload = {
        "sub": str(user_id),
        "exp": expires,
        "type": "refresh",
        "jti": str(uuid4()),
    }
    return jwt.encode(
        payload,
        settings.secret_key,
        algorithm=settings.algorithm,
    )



def decode_auth_token(token: str, expected_type: str) -> dict:
    """Validate bounded signed tokens before database or Redis access."""
    if expected_type not in {"access", "refresh"}:
        raise ValueError("Unsupported token type")
    if not isinstance(token, str) or not 1 <= len(token) <= MAX_TOKEN_LENGTH or not token.isascii():
        raise InvalidTokenError("Invalid token")
    required = ["exp", "sub", "type"]
    if expected_type == "refresh":
        required.append("jti")
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm],
                             options={"require": required})
        subject = payload["sub"]
        if (payload["type"] != expected_type
                or type(payload["exp"]) is not int
                or not isinstance(subject, str) or not 1 <= len(subject) <= 36
                or any(c.isspace() or ord(c) < 33 or ord(c) == 127 for c in subject)):
            raise InvalidTokenError("Invalid token claims")
        if expected_type == "refresh":
            jti = payload["jti"]
            if not isinstance(jti, str) or len(jti) != 36 or str(UUID(jti)) != jti:
                raise InvalidTokenError("Invalid refresh identifier")
        return payload
    except (ValueError, TypeError, OverflowError, KeyError, RecursionError):
        raise InvalidTokenError("Invalid token claims") from None
