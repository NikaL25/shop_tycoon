"""Password hashing (Argon2 via pwdlib), JWT tokens (PyJWT), and HttpOnly cookie + CSRF helpers."""

from datetime import datetime, timedelta, timezone
import hashlib
import secrets
from typing import Any
from fastapi import Response
import jwt
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

from app.core.config import settings
from app.core.exceptions import UnauthorizedError


ACCESS_COOKIE_NAME = "access_token"
REFRESH_COOKIE_NAME = "refresh_token"
CSRF_COOKIE_NAME = "csrf_token"
CSRF_HEADER_NAME = "X-CSRF-Token"

_password_hasher = PasswordHash((Argon2Hasher(),))


def hash_password(plain_password: str) -> str:
    return _password_hasher.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return _password_hasher.verify(plain_password, hashed_password)
    except Exception:
        return False


def hash_token_value(raw_token: str) -> str:
    """SHA-256 digest stored in PostgreSQL so raw refresh JWTs are never stored in plaintext."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def create_access_token(
    *, user_id: int, email: str, expires_delta: timedelta | None = None
) -> str:
    now = datetime.now(timezone.utc)
    expire = now + (
        expires_delta
        if expires_delta is not None
        else timedelta(minutes=settings.access_token_expire_minutes)
    )
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "email": email,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def create_refresh_token(
    *, user_id: int, email: str, expires_delta: timedelta | None = None
) -> tuple[str, str, datetime]:
    """Return (encoded_jwt, jti, expires_at_utc)."""
    now = datetime.now(timezone.utc)
    expire = now + (
        expires_delta
        if expires_delta is not None
        else timedelta(days=settings.refresh_token_expire_days)
    )
    jti = secrets.token_hex(24)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "email": email,
        "type": "refresh",
        "jti": jti,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    token = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    return token, jti, expire


def decode_jwt_token(token: str, *, expected_type: str) -> dict[str, Any]:
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
    except jwt.ExpiredSignatureError as exc:
        raise UnauthorizedError("Your session has expired. Please sign in again.") from exc
    except jwt.InvalidTokenError as exc:
        raise UnauthorizedError("Invalid authentication token.") from exc

    if payload.get("type") != expected_type:
        raise UnauthorizedError("Invalid token type.")
    if not payload.get("sub"):
        raise UnauthorizedError("Invalid token payload.")
    return payload


def set_csrf_cookie(response: Response, csrf_token: str) -> None:
    refresh_max_age = settings.refresh_token_expire_days * 86400
    secure = settings.effective_cookie_secure
    samesite = settings.effective_cookie_samesite
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=csrf_token,
        httponly=False,
        secure=secure,
        samesite=samesite,
        path="/",
        max_age=refresh_max_age,
    )
    # Expose token in response header so cross-origin SPAs (e.g. Vercel -> Render) can read it
    response.headers[CSRF_HEADER_NAME] = csrf_token


def set_auth_cookies(
    response: Response,
    *,
    access_token: str,
    refresh_token: str,
    csrf_token: str,
) -> None:
    access_max_age = settings.access_token_expire_minutes * 60
    refresh_max_age = settings.refresh_token_expire_days * 86400
    secure = settings.effective_cookie_secure
    samesite = settings.effective_cookie_samesite

    response.set_cookie(
        key=ACCESS_COOKIE_NAME,
        value=access_token,
        httponly=True,
        secure=secure,
        samesite=samesite,
        path="/api/v1",
        max_age=access_max_age,
    )
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token,
        httponly=True,
        secure=secure,
        samesite=samesite,
        path="/api/v1/auth",
        max_age=refresh_max_age,
    )
    # Double-submit CSRF token cookie + exposed X-CSRF-Token header for cross-origin SPAs
    set_csrf_cookie(response, csrf_token)


def clear_auth_cookies(response: Response) -> None:
    secure = settings.effective_cookie_secure
    samesite = settings.effective_cookie_samesite
    response.delete_cookie(
        key=ACCESS_COOKIE_NAME,
        path="/api/v1",
        httponly=True,
        secure=secure,
        samesite=samesite,
    )
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        path="/api/v1/auth",
        httponly=True,
        secure=secure,
        samesite=samesite,
    )
    response.delete_cookie(
        key=CSRF_COOKIE_NAME,
        path="/",
        httponly=False,
        secure=secure,
        samesite=samesite,
    )
