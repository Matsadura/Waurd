# app/api/dependencies/auth.py
import secrets

import redis.asyncio as aioredis
from fastapi import Cookie, Depends, Header, Request
from fastapi.security import APIKeyCookie
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.config import settings
from backend.core.email_change import EmailChangeStore
from backend.core.exceptions import ForbiddenException, UnauthorizedException
from backend.core.identifiers import user_id_to_bytes
from backend.core.password_reset import PasswordResetStore
from backend.core.session_store import RedisSessionStore
from backend.core.suspension import ensure_not_suspended
from backend.core.two_factor import TwoFactorStore
from backend.db.session import get_db
from backend.models.user import User, UserRole
from backend.repositories.user import UserRepository
from backend.ws.chat_ws import disconnect

cookie_scheme = APIKeyCookie(name=settings.SESSION_COOKIE_NAME, auto_error=False)


# Shared Redis pool dependency
async def get_redis(request: Request) -> aioredis.Redis:
    return request.app.state.redis


def get_session_store(redis: aioredis.Redis = Depends(get_redis)) -> RedisSessionStore:
    return RedisSessionStore(redis, ttl_seconds=settings.SESSION_TTL_SECONDS)


def get_two_factor_store(redis: aioredis.Redis = Depends(get_redis)) -> TwoFactorStore:
    return TwoFactorStore(
        redis,
        code_ttl_seconds=settings.TWO_FACTOR_CODE_TTL_SECONDS,
        max_attempts=settings.TWO_FACTOR_MAX_ATTEMPTS,
        resend_cooldown_seconds=settings.TWO_FACTOR_RESEND_COOLDOWN_SECONDS,
    )


def get_email_change_store(
    redis: aioredis.Redis = Depends(get_redis),
) -> EmailChangeStore:
    return EmailChangeStore(redis, ttl_seconds=settings.EMAIL_CHANGE_TTL_SECONDS)


def get_password_reset_store(
    redis: aioredis.Redis = Depends(get_redis),
) -> PasswordResetStore:
    return PasswordResetStore(
        redis,
        ttl_seconds=settings.PASSWORD_RESET_TTL_SECONDS,
        cooldown_seconds=settings.PASSWORD_RESET_COOLDOWN_SECONDS,
    )


async def sign_out_everywhere(store: RedisSessionStore, user_id: bytes) -> None:
    """Revoke all the user's sessions and close their open chat sockets."""
    await store.delete_all_user_sessions(user_id)
    await disconnect(user_id)


async def get_current_user(
    session_id: str | None = Depends(cookie_scheme),
    session_store: RedisSessionStore = Depends(get_session_store),
    db: AsyncSession = Depends(get_db, scope="function"),
) -> User:
    """Validate the HTTP session cookie and resolve the authenticated User entity."""
    if not session_id:
        raise UnauthorizedException()

    session_data = await session_store.get_session(session_id)
    if not session_data:
        raise UnauthorizedException("Session expired or invalid")

    user_repo = UserRepository(db)
    user = await user_repo.get_by_id(user_id_to_bytes(session_data["user_id"]))
    if not user:
        raise UnauthorizedException("User not found")
    ensure_not_suspended(user)  # their sessions were revoked; this closes any race
    return user


async def require_game_master(
    current_user: User = Depends(get_current_user),
) -> User:
    """Allow only game masters through."""
    if current_user.role != UserRole.GAME_MASTER:
        raise ForbiddenException("Game master role required")
    return current_user


async def verify_csrf(
    request: Request,
    csrf_token_header: str | None = Header(None, alias="X-CSRF-Token"),
    csrf_token_cookie: str | None = Cookie(None, alias=settings.CSRF_COOKIE_NAME),
) -> None:
    """Double-Submit Cookie CSRF defense for state-mutating requests."""
    if request.method in {"GET", "HEAD", "OPTIONS", "TRACE"}:
        return

    if not csrf_token_header or not csrf_token_cookie:
        raise ForbiddenException("CSRF token missing")

    # Constant-time comparison prevents timing attacks
    if not secrets.compare_digest(csrf_token_header, csrf_token_cookie):
        raise ForbiddenException("CSRF validation failed")
