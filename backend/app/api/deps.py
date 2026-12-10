"""FastAPI async authentication & CSRF verification dependencies."""

import secrets
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.security import (
    ACCESS_COOKIE_NAME,
    CSRF_COOKIE_NAME,
    CSRF_HEADER_NAME,
    decode_jwt_token,
)
from app.database.session import get_db
from app.models import User


bearer_scheme = HTTPBearer(auto_error=False)
SAFE_HTTP_METHODS = {"GET", "HEAD", "OPTIONS"}


def verify_csrf_if_cookie_auth(request: Request, *, used_cookie: bool) -> None:
    """Enforce Double-Submit CSRF header check for cookie-authenticated mutating requests."""
    if not used_cookie or request.method.upper() in SAFE_HTTP_METHODS:
        return
    cookie_csrf = request.cookies.get(CSRF_COOKIE_NAME)
    header_csrf = request.headers.get(CSRF_HEADER_NAME)
    if (
        not cookie_csrf
        or not header_csrf
        or not secrets.compare_digest(cookie_csrf, header_csrf)
    ):
        raise ForbiddenError("CSRF validation failed. Please refresh the page and try again.")


async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Authenticate the current user from Bearer header or HttpOnly access_token cookie."""
    token: str | None = None
    used_cookie = False

    if credentials is not None and credentials.credentials:
        token = credentials.credentials
    else:
        token = request.cookies.get(ACCESS_COOKIE_NAME)
        if token:
            used_cookie = True

    if not token:
        raise UnauthorizedError("Authentication required. Please sign in.")

    verify_csrf_if_cookie_auth(request, used_cookie=used_cookie)

    payload = decode_jwt_token(token, expected_type="access")
    try:
        user_id = int(payload["sub"])
    except (TypeError, ValueError) as exc:
        raise UnauthorizedError("Invalid authentication token.") from exc

    user = await db.get(User, user_id)
    if user is None:
        raise UnauthorizedError("User account not found.")
    if not user.is_active:
        raise UnauthorizedError("This account is inactive.")

    return user
