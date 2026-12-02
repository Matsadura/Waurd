"""Game master tools: manage players, moderate chat, end stuck matches, and
the audit log every change here writes to."""

from datetime import timedelta
from uuid import UUID

import redis.asyncio as aioredis
from backend.api.dependencies.auth import (
    get_password_reset_store,
    get_redis,
    get_session_store,
    require_game_master,
    sign_out_everywhere,
)
from backend.api.v1.endpoints.password import send_reset_link
from backend.core.avatars import delete_avatar
from backend.core.config import settings
from backend.core.email import EmailSender, get_email_sender
from backend.core.exceptions import (
    BadRequestException,
    EntityNotFoundException,
    ServiceUnavailableException,
    TooManyRequestsException,
    UserAlreadyExistsException,
)
from backend.core.identifiers import user_id_to_string
from backend.core.password_reset import PasswordResetStore
from backend.core.session_store import RedisSessionStore
from backend.core.suspension import INDEFINITELY, now
from backend.db.uow import UnitOfWork
from backend.models.admin_action import AdminAction
from backend.models.chat import ChannelType, ChatMessage
from backend.models.match import Match, MatchStatus
from backend.models.user import OAuthProvider, User, UserRole
from backend.schemas.admin import (
    AdminActionListResponse,
    AdminActionResponse,
    AdminChatListResponse,
    AdminChatMessageResponse,
    AdminMatchListResponse,
    AdminMatchResponse,
    AdminStatsResponse,
    AdminUserDetailResponse,
    AdminUserListResponse,
    AdminUserResponse,
    AdminUserUpdateRequest,
    SuspendRequest,
    UserSort,
)
from backend.ws import chat_ws, match_ws
from backend.ws.records import abandon
from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

# Every route needs a game master; the router adds CSRF on top.
router = APIRouter(
    prefix="/admin",
    tags=["Admin"],
    dependencies=[Depends(require_game_master)],
)

SORTS = {
    "newest": [User.created_at.desc(), User.username],
    "oldest": [User.created_at, User.username],
    "username": [User.username],
    # online first, then the most recently seen; never-seen last
    "last_seen": [User.is_online.desc(), User.last_seen_at.desc(), User.username],
}


async def _get_user(uow: UnitOfWork, user_id: UUID) -> User:
    user = await uow.users.get_by_id(user_id.bytes)
    if user is None:
        raise EntityNotFoundException("User not found")
    return user


def log(
    db: AsyncSession,
    admin: User,
    action: str,
    target: User | None = None,
    **details: object,
) -> None:
    """Add an audit log entry; it is saved with the change it describes."""
    db.add(
        AdminAction(
            admin_id=admin.id,
            admin_username=admin.username,
            target_id=target.id if target else None,
            target_username=target.username if target else None,
            action=action,
            details=details or None,
        )
    )


def _suspended() -> object:
    return User.suspended_until > now()


def _failures_key(user: User) -> str:
    return f"login-failures:{user.email.lower()}"  # the key login counts in


# --- players ---


@router.get("/users", response_model=AdminUserListResponse)
async def list_users(
    q: str | None = Query(
        None, max_length=255, description="Username or email contains"
    ),
    role: UserRole | None = None,
    provider: OAuthProvider | None = None,
    online: bool | None = None,
    suspended: bool | None = None,
    sort: UserSort = "newest",
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    uow: UnitOfWork = Depends(),
) -> AdminUserListResponse:
    """List users, newest first unless sorted otherwise."""
    filters = []
    if q:
        pattern = f"%{q}%"
        filters.append(or_(User.username.ilike(pattern), User.email.ilike(pattern)))
    if role is not None:
        filters.append(User.role == role)
    if provider is not None:
        filters.append(User.oauth_provider == provider)
    if online is not None:
        filters.append(User.is_online.is_(online))
    if suspended is True:
        filters.append(_suspended())
    elif suspended is False:
        filters.append(
            or_(User.suspended_until.is_(None), User.suspended_until <= now())
        )

    async with uow:
        users = await uow.users.list(
            *filters, order_by=SORTS[sort], limit=limit, offset=offset
        )
        total = await uow.users.count(*filters)
        return AdminUserListResponse(
            users=[AdminUserResponse.model_validate(user) for user in users],
            total=total,
        )


@router.get("/users/{user_id}", response_model=AdminUserDetailResponse)
async def get_user(
    user_id: UUID,
    redis: aioredis.Redis = Depends(get_redis),
    uow: UnitOfWork = Depends(),
) -> AdminUserDetailResponse:
    async with uow:
        user = await _get_user(uow, user_id)
        failures = int(await redis.get(_failures_key(user)) or 0)
        return AdminUserDetailResponse.model_validate(user).model_copy(
            update={
                "login_failures": failures,
                "login_locked": failures >= settings.LOGIN_MAX_FAILURES,
            }
        )


@router.patch("/users/{user_id}", response_model=AdminUserResponse)
async def update_user(
    user_id: UUID,
    payload: AdminUserUpdateRequest,
    game_master: User = Depends(require_game_master),
    uow: UnitOfWork = Depends(),
) -> AdminUserResponse:
    """Edit a user's profile or role."""
    changes = payload.model_dump(exclude_unset=True, exclude_none=True)

    async with uow:
        user = await _get_user(uow, user_id)
        # Keeps at least one game master: nobody can demote themselves.
        if "role" in changes and user.id == game_master.id:
            raise BadRequestException("You cannot change your own role")
        if changes.get(
            "username", user.username
        ) != user.username and await uow.users.get_by_username(changes["username"]):
            raise UserAlreadyExistsException("Username already taken.")
        if changes.get(
            "email", user.email
        ) != user.email and await uow.users.get_by_email(changes["email"]):
            raise UserAlreadyExistsException("Email already registered.")

        changed = {k: v for k, v in changes.items() if getattr(user, k) != v}
        if changed:
            # logged under the name they had, with the new values
            log(
                uow.session,
                game_master,
                "SET_ROLE" if set(changed) == {"role"} else "UPDATE_USER",
                user,
                **{k: getattr(v, "value", v) for k, v in changed.items()},
            )
        user = await uow.users.update(user, changes)
        await uow.commit()
        await uow.session.refresh(user)
        return AdminUserResponse.model_validate(user)


@router.delete("/users/{user_id}/avatar", response_model=AdminUserResponse)
async def remove_avatar(
    user_id: UUID,
    game_master: User = Depends(require_game_master),
    uow: UnitOfWork = Depends(),
) -> AdminUserResponse:
    """Remove a user's avatar, uploaded or external; the default image shows."""
    async with uow:
        user = await _get_user(uow, user_id)
        delete_avatar(user.id)
        log(uow.session, game_master, "REMOVE_AVATAR", user)
        user = await uow.users.update(user, {"avatar_url": None})
        await uow.commit()
        await uow.session.refresh(user)
        return AdminUserResponse.model_validate(user)


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: UUID,
    game_master: User = Depends(require_game_master),
    session_store: RedisSessionStore = Depends(get_session_store),
    uow: UnitOfWork = Depends(),
) -> None:
    """Delete a user with everything that belongs to them."""
    if user_id.bytes == game_master.id:
        raise BadRequestException("You cannot delete your own account here")

    async with uow:
        user = await _get_user(uow, user_id)
        log(uow.session, game_master, "DELETE_USER", user, email=user.email)
        # A SQL DELETE lets the database's ON DELETE rules remove friendships,
        # stats and matches, without loading every relationship into memory.
        await uow.users.delete_by_id(user_id.bytes)
        await uow.commit()

    await sign_out_everywhere(session_store, user_id.bytes)
    delete_avatar(user_id.bytes)


# --- suspension ---


@router.post("/users/{user_id}/suspension", response_model=AdminUserResponse)
async def suspend_user(
    user_id: UUID,
    payload: SuspendRequest,
    game_master: User = Depends(require_game_master),
    session_store: RedisSessionStore = Depends(get_session_store),
    uow: UnitOfWork = Depends(),
) -> AdminUserResponse:
    """Block sign-in for some days, or until lifted, and sign them out now.
    Suspending again replaces the end date and the reason."""
    if user_id.bytes == game_master.id:
        raise BadRequestException("You cannot suspend yourself")

    until = (
        INDEFINITELY if payload.days is None else now() + timedelta(days=payload.days)
    )
    async with uow:
        user = await _get_user(uow, user_id)
        log(
            uow.session,
            game_master,
            "SUSPEND",
            user,
            days=payload.days,
            reason=payload.reason,
        )
        user = await uow.users.update(
            user, {"suspended_until": until, "suspension_reason": payload.reason}
        )
        await uow.commit()
        await uow.session.refresh(user)
        result = AdminUserResponse.model_validate(user)

    await sign_out_everywhere(session_store, user_id.bytes)
    return result


@router.delete("/users/{user_id}/suspension", response_model=AdminUserResponse)
async def lift_suspension(
    user_id: UUID,
    game_master: User = Depends(require_game_master),
    uow: UnitOfWork = Depends(),
) -> AdminUserResponse:
    async with uow:
        user = await _get_user(uow, user_id)
        if user.suspended_until is not None:
            log(uow.session, game_master, "LIFT_SUSPENSION", user)
            user = await uow.users.update(
                user, {"suspended_until": None, "suspension_reason": None}
            )
            await uow.commit()
            await uow.session.refresh(user)
        return AdminUserResponse.model_validate(user)


# --- support ---


@router.post("/users/{user_id}/sign-out", status_code=status.HTTP_204_NO_CONTENT)
async def sign_user_out(
    user_id: UUID,
    game_master: User = Depends(require_game_master),
    session_store: RedisSessionStore = Depends(get_session_store),
    uow: UnitOfWork = Depends(),
) -> None:
    """End every session and close their chat."""
    async with uow:
        user = await _get_user(uow, user_id)
        log(uow.session, game_master, "SIGN_OUT", user)
        await uow.commit()
    await sign_out_everywhere(session_store, user_id.bytes)


@router.delete("/users/{user_id}/login-lockout", status_code=status.HTTP_204_NO_CONTENT)
async def clear_login_lockout(
    user_id: UUID,
    game_master: User = Depends(require_game_master),
    redis: aioredis.Redis = Depends(get_redis),
    uow: UnitOfWork = Depends(),
) -> None:
    """Forget the wrong passwords, so they can sign in again right away."""
    async with uow:
        user = await _get_user(uow, user_id)
        await redis.delete(_failures_key(user))
        log(uow.session, game_master, "CLEAR_LOCKOUT", user)
        await uow.commit()


@router.post("/users/{user_id}/password-reset", status_code=status.HTTP_202_ACCEPTED)
async def send_password_reset(
    user_id: UUID,
    background_tasks: BackgroundTasks,
    game_master: User = Depends(require_game_master),
    store: PasswordResetStore = Depends(get_password_reset_store),
    sender: EmailSender = Depends(get_email_sender),
    uow: UnitOfWork = Depends(),
) -> None:
    """Email them the same reset link as "forgot password"."""
    if not sender.is_configured:
        raise ServiceUnavailableException("Email delivery is not configured")

    async with uow:
        user = await _get_user(uow, user_id)
        if not user.password_hash:
            raise BadRequestException(
                "This account signs in with Google only; it has no password to reset"
            )
        if not await store.claim_send_slot(user.id):
            raise TooManyRequestsException(
                "A reset email was sent less than a minute ago. Try again shortly."
            )
        token = await store.create_token(user.id)
        log(uow.session, game_master, "PASSWORD_RESET", user)
        await uow.commit()
        background_tasks.add_task(
            send_reset_link, sender, store, user.id, user.email, token
        )


@router.delete("/users/{user_id}/two-factor", response_model=AdminUserResponse)
async def disable_two_factor(
    user_id: UUID,
    game_master: User = Depends(require_game_master),
    uow: UnitOfWork = Depends(),
) -> AdminUserResponse:
    """Turn 2FA off for someone who lost access to their email."""
    async with uow:
        user = await _get_user(uow, user_id)
        if user.two_factor_enabled:
            log(uow.session, game_master, "DISABLE_2FA", user)
            user = await uow.users.update(user, {"two_factor_enabled": False})
            await uow.commit()
            await uow.session.refresh(user)
        return AdminUserResponse.model_validate(user)


# --- overview ---


@router.get("/stats", response_model=AdminStatsResponse)
async def stats(uow: UnitOfWork = Depends()) -> AdminStatsResponse:
    today = now().replace(hour=0, minute=0, second=0, microsecond=0)
    async with uow:
        users = uow.users

        async def matches(*clauses: object) -> int:
            return await uow.session.scalar(
                select(func.count()).select_from(Match).where(*clauses)
            )

        return AdminStatsResponse(
            players=await users.count(),
            online=await users.count(User.is_online.is_(True)),
            game_masters=await users.count(User.role == UserRole.GAME_MASTER),
            suspended=await users.count(_suspended()),
            live_matches=await matches(Match.status == MatchStatus.ACTIVE),
            matches_today=await matches(
                Match.status == MatchStatus.FINISHED, Match.ended_at >= today
            ),
            new_players_week=await users.count(
                User.created_at >= now() - timedelta(days=7)
            ),
        )


# --- matches ---


def _match_response(match: Match) -> AdminMatchResponse:
    match_id = str(UUID(bytes=match.id))
    live = match_ws.matches.get(match_id)
    return AdminMatchResponse(
        id=match_id,
        status=match.status,
        player1_id=user_id_to_string(match.player1_id),
        player1_username=match.player1.username,
        player2_id=match.player2_id and user_id_to_string(match.player2_id),
        player2_username=match.player2.username if match.player2 else None,
        time_control_seconds=match.time_control_seconds,
        mode=match.mode,
        created_at=match.created_at,
        started_at=match.started_at,
        live=live is not None,
        turn=live.turn if live else None,
    )


@router.get("/matches", response_model=AdminMatchListResponse)
async def list_matches(
    match_status: MatchStatus = Query(MatchStatus.ACTIVE, alias="status"),
    user_id: UUID | None = Query(None, description="Only this player's matches"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    uow: UnitOfWork = Depends(),
) -> AdminMatchListResponse:
    """Matches in one status, oldest first, so the stuck ones lead."""
    filters = [Match.status == match_status]
    if user_id is not None:
        filters.append(
            or_(Match.player1_id == user_id.bytes, Match.player2_id == user_id.bytes)
        )
    async with uow:
        rows = await uow.session.scalars(
            select(Match)
            .where(*filters)
            .options(selectinload(Match.player1), selectinload(Match.player2))
            .order_by(Match.created_at, Match.id)
            .limit(limit)
            .offset(offset)
        )
        total = await uow.session.scalar(
            select(func.count()).select_from(Match).where(*filters)
        )
        return AdminMatchListResponse(
            matches=[_match_response(m) for m in rows], total=total
        )


@router.post("/matches/{match_id}/end", status_code=status.HTTP_204_NO_CONTENT)
async def end_match(
    match_id: UUID,
    request: Request,
    game_master: User = Depends(require_game_master),
    uow: UnitOfWork = Depends(),
) -> None:
    """End an ACTIVE match with no winner and no rating change, and free both
    players. A game in progress is stopped and its players told."""
    key = str(match_id)
    async with uow:
        match = await uow.matches.get_match_by_id(match_id.bytes)
        if match is None:
            raise EntityNotFoundException("Match not found")
        if match.status != MatchStatus.ACTIVE:
            raise BadRequestException("Only an active match can be ended")
        if key in match_ws.ending:
            raise BadRequestException("The match is being saved; it ends by itself")
        players = [match.player1_id, match.player2_id]

    await match_ws.abort(request.app, key)  # a game on this server
    await abandon(request.app, key)  # no game in memory: just the row

    async with uow:
        names = [
            u.username for p in players if p and (u := await uow.users.get_by_id(p))
        ]
        log(uow.session, game_master, "END_MATCH", match_id=key, players=names)
        await uow.commit()


# --- chat ---


def _chat_response(message: ChatMessage) -> AdminChatMessageResponse:
    return AdminChatMessageResponse(
        id=message.id,
        channel=message.channel_type,
        sender_id=user_id_to_string(message.sender_id),
        sender_username=message.sender.username,
        receiver_id=message.receiver_id and user_id_to_string(message.receiver_id),
        receiver_username=message.receiver.username if message.receiver else None,
        match_id=message.match_id and str(UUID(bytes=message.match_id)),
        text=message.message_content,
        created_at=message.created_at,
    )


@router.get("/chat", response_model=AdminChatListResponse)
async def list_chat(
    channel: ChannelType | None = None,
    user_id: UUID | None = Query(None, description="Sent or received by this player"),
    q: str | None = Query(None, max_length=255, description="Text contains"),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    uow: UnitOfWork = Depends(),
) -> AdminChatListResponse:
    """Chat messages, newest first."""
    filters = []
    if channel is not None:
        filters.append(ChatMessage.channel_type == channel)
    if user_id is not None:
        filters.append(
            or_(
                ChatMessage.sender_id == user_id.bytes,
                ChatMessage.receiver_id == user_id.bytes,
            )
        )
    if q:
        filters.append(ChatMessage.message_content.ilike(f"%{q}%"))
    async with uow:
        rows = await uow.session.scalars(
            select(ChatMessage)
            .where(*filters)
            .options(
                selectinload(ChatMessage.sender), selectinload(ChatMessage.receiver)
            )
            .order_by(ChatMessage.id.desc())
            .limit(limit)
            .offset(offset)
        )
        total = await uow.session.scalar(
            select(func.count()).select_from(ChatMessage).where(*filters)
        )
        return AdminChatListResponse(
            messages=[_chat_response(m) for m in rows], total=total
        )


@router.delete("/chat/{message_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_chat_message(
    message_id: int,
    game_master: User = Depends(require_game_master),
    uow: UnitOfWork = Depends(),
) -> None:
    """Delete a message from the history, and tell the open chats that showed
    it (CHAT_DELETED with its id) so they can take it down."""
    async with uow:
        message = await uow.session.get(
            ChatMessage, message_id, options=[selectinload(ChatMessage.sender)]
        )
        if message is None:
            raise EntityNotFoundException("Message not found")
        channel = message.channel_type
        if channel == ChannelType.GLOBAL:
            recipients = list(chat_ws.sockets)
        elif channel == ChannelType.DIRECT:
            recipients = [message.sender_id, message.receiver_id]
        else:
            match = await uow.matches.get_match_by_id(message.match_id)
            recipients = [match.player1_id, match.player2_id] if match else []
        log(
            uow.session,
            game_master,
            "DELETE_MESSAGE",
            message.sender,
            message_id=message.id,
            channel=channel.value,
            text=message.message_content,
        )
        await uow.session.delete(message)
        await uow.commit()

    await chat_ws.push(
        [user_id_to_string(r) for r in recipients if r],
        {"type": "CHAT_DELETED", "id": message_id, "channel": channel.value},
    )


# --- audit log ---


@router.get("/audit", response_model=AdminActionListResponse)
async def audit_log(
    target_id: UUID | None = Query(None, description="Only actions on this player"),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    uow: UnitOfWork = Depends(),
) -> AdminActionListResponse:
    """What game masters did, newest first."""
    filters = [] if target_id is None else [AdminAction.target_id == target_id.bytes]
    async with uow:
        rows = await uow.session.scalars(
            select(AdminAction)
            .where(*filters)
            .order_by(AdminAction.id.desc())
            .limit(limit)
            .offset(offset)
        )
        total = await uow.session.scalar(
            select(func.count()).select_from(AdminAction).where(*filters)
        )
        return AdminActionListResponse(
            actions=[AdminActionResponse.model_validate(a) for a in rows], total=total
        )
