"""Async AuthService: Argon2 registration, JWT login, refresh rotation with reuse detection, and logout."""

from datetime import datetime, timezone
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BusinessRuleError, UnauthorizedError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_jwt_token,
    generate_csrf_token,
    hash_password,
    hash_token_value,
    verify_password,
)
from app.database.seed import seed_user_business
from app.models import RefreshToken, User


class AuthService:
    """Manages user lifecycle, JWT tokens, and atomic starter-business bootstrap."""

    @staticmethod
    def _normalize_email(email: str) -> str:
        return email.strip().lower()

    @classmethod
    async def _issue_session_tokens(
        cls, db: AsyncSession, user: User
    ) -> tuple[str, str, str]:
        access_token = create_access_token(user_id=user.id, email=user.email)
        refresh_token, jti, expires_at = create_refresh_token(
            user_id=user.id, email=user.email
        )
        csrf_token = generate_csrf_token()
        db.add(
            RefreshToken(
                user_id=user.id,
                jti=jti,
                token_hash=hash_token_value(refresh_token),
                expires_at=expires_at,
            )
        )
        await db.flush()
        return access_token, refresh_token, csrf_token

    @classmethod
    async def register(
        cls, db: AsyncSession, *, email: str, password: str
    ) -> tuple[User, str, str, str]:
        normalized = cls._normalize_email(email)
        existing = await db.scalar(select(User).where(User.email == normalized))
        if existing is not None:
            raise BusinessRuleError("An account with this email already exists.")

        try:
            async with db.begin_nested():
                user = User(
                    email=normalized,
                    hashed_password=hash_password(password),
                    is_active=True,
                )
                db.add(user)
                await db.flush()

                # Atomically bootstrap isolated BusinessState + Sunrise Corner Stall for this user
                await seed_user_business(db, owner_id=user.id, commit=False)
                access_token, refresh_token, csrf_token = await cls._issue_session_tokens(
                    db, user
                )

            await db.commit()
            await db.refresh(user)
            return user, access_token, refresh_token, csrf_token
        except Exception:
            await db.rollback()
            raise

    @classmethod
    async def login(
        cls, db: AsyncSession, *, email: str, password: str
    ) -> tuple[User, str, str, str]:
        normalized = cls._normalize_email(email)
        user = await db.scalar(select(User).where(User.email == normalized))
        if user is None or not verify_password(password, user.hashed_password):
            raise UnauthorizedError("Invalid email or password.")
        if not user.is_active:
            raise UnauthorizedError("This account is inactive.")

        access_token, refresh_token, csrf_token = await cls._issue_session_tokens(db, user)
        await db.commit()
        return user, access_token, refresh_token, csrf_token

    @classmethod
    async def refresh(
        cls, db: AsyncSession, *, raw_refresh_token: str | None
    ) -> tuple[User, str, str, str]:
        if not raw_refresh_token:
            raise UnauthorizedError("Refresh token is missing.")

        payload = decode_jwt_token(raw_refresh_token, expected_type="refresh")
        jti = payload.get("jti")
        user_id = int(payload["sub"])
        if not jti:
            raise UnauthorizedError("Invalid refresh token.")

        now = datetime.now(timezone.utc)
        # Lock token row so concurrent refresh requests cannot race
        token_row = await db.scalar(
            select(RefreshToken).where(RefreshToken.jti == jti).with_for_update()
        )
        if token_row is None or token_row.user_id != user_id:
            raise UnauthorizedError("Refresh token is not recognized.")

        # Reuse detection: if a revoked token is presented again, revoke ALL tokens for this user
        if token_row.revoked_at is not None:
            await db.execute(
                update(RefreshToken)
                .where(
                    RefreshToken.user_id == user_id,
                    RefreshToken.revoked_at.is_(None),
                )
                .values(revoked_at=now)
            )
            await db.commit()
            raise UnauthorizedError(
                "Refresh token has already been used or revoked. Please sign in again."
            )

        if token_row.expires_at <= now:
            token_row.revoked_at = now
            await db.commit()
            raise UnauthorizedError("Refresh token has expired. Please sign in again.")

        if token_row.token_hash != hash_token_value(raw_refresh_token):
            raise UnauthorizedError("Invalid refresh token signature.")

        user = await db.get(User, user_id)
        if user is None or not user.is_active:
            raise UnauthorizedError("Account is inactive or no longer exists.")

        # Rotate refresh token atomically
        token_row.revoked_at = now
        access_token, new_refresh_token, csrf_token = await cls._issue_session_tokens(
            db, user
        )
        await db.commit()
        return user, access_token, new_refresh_token, csrf_token

    @classmethod
    async def logout(cls, db: AsyncSession, *, raw_refresh_token: str | None) -> None:
        if not raw_refresh_token:
            return
        try:
            payload = decode_jwt_token(raw_refresh_token, expected_type="refresh")
        except UnauthorizedError:
            return

        jti = payload.get("jti")
        if not jti:
            return

        now = datetime.now(timezone.utc)
        token_row = await db.scalar(select(RefreshToken).where(RefreshToken.jti == jti))
        if token_row is not None and token_row.revoked_at is None:
            token_row.revoked_at = now
            await db.commit()
