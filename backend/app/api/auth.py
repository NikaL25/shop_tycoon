"""Authentication REST endpoints: register, login, refresh, logout, and current user."""

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, verify_csrf_if_cookie_auth
from app.core.security import (
    CSRF_COOKIE_NAME,
    CSRF_HEADER_NAME,
    REFRESH_COOKIE_NAME,
    clear_auth_cookies,
    generate_csrf_token,
    set_auth_cookies,
    set_csrf_cookie,
)
from app.database.session import get_db
from app.models import User
from app.schemas.auth import (
    AuthResponse,
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    UserResponse,
)
from app.schemas.common import MessageResponse
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def register(
    payload: RegisterRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> AuthResponse:
    user, access_token, refresh_token, csrf_token = await AuthService.register(
        db, email=payload.email, password=payload.password
    )
    set_auth_cookies(
        response,
        access_token=access_token,
        refresh_token=refresh_token,
        csrf_token=csrf_token,
    )
    return AuthResponse(
        user=UserResponse.model_validate(user),
        access_token=access_token,
        csrf_token=csrf_token,
    )


@router.post("/login", response_model=AuthResponse)
async def login(
    payload: LoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> AuthResponse:
    user, access_token, refresh_token, csrf_token = await AuthService.login(
        db, email=payload.email, password=payload.password
    )
    set_auth_cookies(
        response,
        access_token=access_token,
        refresh_token=refresh_token,
        csrf_token=csrf_token,
    )
    return AuthResponse(
        user=UserResponse.model_validate(user),
        access_token=access_token,
        csrf_token=csrf_token,
    )


@router.post("/refresh", response_model=AuthResponse)
async def refresh_session(
    request: Request,
    response: Response,
    payload: RefreshRequest | None = None,
    db: AsyncSession = Depends(get_db),
) -> AuthResponse:
    cookie_refresh = request.cookies.get(REFRESH_COOKIE_NAME)
    body_refresh = payload.refresh_token if payload else None
    used_cookie = bool(cookie_refresh and not body_refresh)
    verify_csrf_if_cookie_auth(request, used_cookie=used_cookie)

    raw_refresh = body_refresh or cookie_refresh
    user, access_token, new_refresh, csrf_token = await AuthService.refresh(
        db, raw_refresh_token=raw_refresh
    )
    set_auth_cookies(
        response,
        access_token=access_token,
        refresh_token=new_refresh,
        csrf_token=csrf_token,
    )
    return AuthResponse(
        user=UserResponse.model_validate(user),
        access_token=access_token,
        csrf_token=csrf_token,
    )


@router.post("/logout", response_model=MessageResponse)
async def logout(
    request: Request,
    response: Response,
    payload: RefreshRequest | None = None,
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    cookie_refresh = request.cookies.get(REFRESH_COOKIE_NAME)
    body_refresh = payload.refresh_token if payload else None
    used_cookie = bool(cookie_refresh and not body_refresh)
    if used_cookie:
        verify_csrf_if_cookie_auth(request, used_cookie=True)

    await AuthService.logout(db, raw_refresh_token=body_refresh or cookie_refresh)
    clear_auth_cookies(response)
    return MessageResponse(message="Signed out successfully.")


@router.get("/me", response_model=UserResponse)
async def get_me(
    request: Request,
    response: Response,
    current_user: User = Depends(get_current_user),
) -> UserResponse:
    # Re-expose active CSRF token in response header so cross-origin SPAs recover it after page reload
    csrf_token = request.cookies.get(CSRF_COOKIE_NAME)
    if csrf_token:
        response.headers[CSRF_HEADER_NAME] = csrf_token
    else:
        set_csrf_cookie(response, generate_csrf_token())
    return UserResponse.model_validate(current_user)
