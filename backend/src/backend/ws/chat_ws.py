"""Chat over one WebSocket per user: global, direct and match messages.

The same socket tells whether a user is online: they are while at least one of
their tabs has it open. It also carries live notifications (friend requests,
friends coming online). Friend requests and acceptances are also saved, so a
player who was away reads them from GET /notifications.
"""

import asyncio
import logging
import time
import uuid

from backend.core.config import settings
from backend.core.identifiers import user_id_to_bytes, user_id_to_string
from backend.core.session_store import RedisSessionStore
from backend.db.session import async_session_maker
from backend.models.chat import ChannelType, ChatMessage
from backend.models.friendship import FriendshipStatus
from backend.models.user import User
from backend.repositories.friendship import FriendshipRepository
from backend.repositories.match import MatchRepository
from backend.repositories.user import UserRepository
from backend.schemas.chat import chat_message_response
from backend.ws.match_ws import user_id_from_cookie
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy import func, select, update

logger = logging.getLogger("uvicorn.error")

router = APIRouter()
MAX_LENGTH = 500
sockets: dict[str, set[WebSocket]] = {}  # user id -> open chat sockets, one per tab
presence_lock = asyncio.Lock()
SIGNED_OUT = 4401  # close code: the session is gone, don't reconnect with it
RECHECK_SECONDS = 60  # an idle socket's session is checked this often at most


async def push(user_ids: list[str], message: dict) -> None:
    """Send a message to every open chat tab of these users; offline users get
    nothing."""
    for user_id in set(user_ids):
        for socket in list(sockets.get(user_id, ())):
            try:
                if not await still_signed_in(socket):
                    await socket.close(code=SIGNED_OUT)
                    continue
                await socket.send_json(message)
            except (WebSocketDisconnect, RuntimeError):
                pass  # that socket's own loop notices the drop and cleans up


def player(user: User) -> dict:
    """How a notification names a player."""
    return {
        "id": user_id_to_string(user.id),
        "username": user.username,
        "avatar_url": user.avatar_url,
    }


async def save_presence(user: User) -> None:
    """Store whether the user has a chat socket open, and when they left, then
    tell their friends who are online.

    One write at a time, each reading the sockets just before it writes: when a
    tab reloads, the last write then matches the sockets actually open.
    """
    async with presence_lock:
        online = bool(sockets.get(user_id_to_string(user.id)))
        values = (
            {"is_online": True}
            if online
            else {"is_online": False, "last_seen_at": func.now()}
        )
        async with async_session_maker() as db:
            await db.execute(update(User).where(User.id == user.id).values(**values))
            await db.commit()
            last_seen = await db.scalar(
                select(User.last_seen_at).where(User.id == user.id)
            )
            friends = await FriendshipRepository(db).accepted_friend_ids(user.id)
        await push(
            [user_id_to_string(f) for f in friends],
            {
                "type": "PRESENCE_UPDATE",
                "user_id": user_id_to_string(user.id),
                "is_online": online,
                "last_seen_at": None
                if online or last_seen is None
                else last_seen.isoformat(),
            },
        )


async def notify_friend_request(
    notification_id: int, request_id: int, sender: dict, recipient_id: bytes
) -> None:
    """A request just arrived: tell the recipient."""
    await push(
        [user_id_to_string(recipient_id)],
        {
            "type": "SOCIAL_NOTIFICATION",
            "kind": "FRIEND_REQUEST",
            "notification_id": notification_id,
            "request_id": request_id,
            "user": sender,
        },
    )


async def notify_challenge(
    notification_id: int, challenger: dict, opponent_id: bytes, challenge: dict
) -> None:
    """Someone opened a private duel for this player: tell them."""
    await push(
        [user_id_to_string(opponent_id)],
        {
            "type": "SOCIAL_NOTIFICATION",
            "kind": "MATCH_CHALLENGE",
            "notification_id": notification_id,
            "challenge": challenge,
            "user": challenger,
        },
    )


async def notify_challenge_declined(
    notification_id: int, decliner: dict, challenger_id: bytes, match_id: str
) -> None:
    """The challenged player said no: tell the challenger, whose lobby closed."""
    await push(
        [user_id_to_string(challenger_id)],
        {
            "type": "SOCIAL_NOTIFICATION",
            "kind": "CHALLENGE_DECLINED",
            "notification_id": notification_id,
            "match_id": match_id,
            "user": decliner,
        },
    )


async def notify_friend_accepted(
    notification_id: int, request_id: int, accepter: dict, sender_id: bytes
) -> None:
    """The recipient said yes: tell whoever sent the request."""
    await push(
        [user_id_to_string(sender_id)],
        {
            "type": "SOCIAL_NOTIFICATION",
            "kind": "FRIEND_ACCEPTED",
            "notification_id": notification_id,
            "request_id": request_id,
            "user": accepter,
        },
    )


async def disconnect(user_id: bytes | str, session_id: str | None = None) -> None:
    """Close the user's chat sockets when their sessions are revoked: all of
    them, or only those opened with session_id (a logout)."""
    for socket in list(sockets.get(user_id_to_string(user_id), ())):
        if session_id is not None and socket.state.session_id != session_id:
            continue
        try:
            await socket.close(code=SIGNED_OUT)
        except RuntimeError:
            pass  # already closing


def session_store(ws: WebSocket) -> RedisSessionStore:
    return RedisSessionStore(
        ws.app.state.redis, ttl_seconds=settings.SESSION_TTL_SECONDS
    )


async def session_alive(ws: WebSocket) -> bool:
    """Whether the session this socket was opened with is still valid: it may
    have expired or been revoked since. Sending is activity: this extends it."""
    alive = await session_store(ws).get_session(ws.state.session_id) is not None
    if alive:
        ws.state.checked_at = time.monotonic()
    return alive


async def still_signed_in(ws: WebSocket) -> bool:
    """Before delivering to a socket that may only be listening: its session
    may have expired. Checked at most once a minute, and only reading it, so
    listening doesn't keep the session alive."""
    if time.monotonic() - ws.state.checked_at < RECHECK_SECONDS:
        return True
    # marked checked only once it passes: a push arriving meanwhile checks too
    alive = await session_store(ws).session_exists(ws.state.session_id)
    if alive:
        ws.state.checked_at = time.monotonic()
    return alive


async def reset_online_status() -> None:
    """Sockets don't survive a restart: nobody is online until they reconnect."""
    async with async_session_maker() as db:
        await db.execute(
            update(User)
            .where(User.is_online.is_(True))
            .values(is_online=False, last_seen_at=func.now())
        )
        await db.commit()


def text_field(message: object, name: str) -> str:
    value = message.get(name) if isinstance(message, dict) else None
    if not isinstance(value, str):
        raise ValueError(f'"{name}" must be a string.')
    return value


async def send(user: User, message: object) -> None:
    """Save one chat message and deliver it to everyone who should see it."""
    try:
        channel = ChannelType(text_field(message, "type"))
    except ValueError:
        raise ValueError('"type" must be GLOBAL, DIRECT or MATCH.') from None
    text = text_field(message, "text").strip()
    if not text:
        raise ValueError("The message is empty.")
    if len(text) > MAX_LENGTH:
        raise ValueError(f"Messages are at most {MAX_LENGTH} characters.")

    row = ChatMessage(sender_id=user.id, channel_type=channel, message_content=text)
    async with async_session_maker() as db:
        if channel == ChannelType.GLOBAL:
            recipients = list(sockets)  # everyone online
        elif channel == ChannelType.DIRECT:
            receiver = await UserRepository(db).get_by_id(
                user_id_to_bytes(text_field(message, "to"))
            )
            if receiver is None or receiver.id == user.id:
                raise ValueError("No such player.")
            link = await FriendshipRepository(db).get_by_users(user.id, receiver.id)
            if link is not None and link.status == FriendshipStatus.BLOCKED:
                raise ValueError("You can't message this player.")
            row.receiver_id = receiver.id
            recipients = [user_id_to_string(user.id), user_id_to_string(receiver.id)]
        else:
            match_id = uuid.UUID(text_field(message, "match_id")).bytes
            match = await MatchRepository(db).get_match_by_id(match_id)
            if match is None or user.id not in (match.player1_id, match.player2_id):
                raise ValueError("You're not a player in this match.")
            row.match_id = match.id
            recipients = [
                user_id_to_string(p) for p in (match.player1_id, match.player2_id) if p
            ]
        db.add(row)
        await db.commit()

    out = {
        "type": "CHAT_MESSAGE",
        **chat_message_response(row, user.username).model_dump(mode="json"),
    }
    await push(recipients, out)


@router.websocket("/chat")
async def chat(ws: WebSocket) -> None:
    origin = ws.headers.get("origin")
    if origin not in settings.CORS_ORIGINS:
        logger.info("Chat WS rejected: origin %r is not allowed", origin)
        await ws.close()
        return

    user_id = await user_id_from_cookie(ws)
    if user_id is None:
        logger.info("Chat WS rejected: no valid session cookie")
        await ws.close()
        return
    async with async_session_maker() as db:
        user = await UserRepository(db).get_by_id(user_id_to_bytes(user_id))
    if user is None:
        await ws.close()
        return

    await ws.accept()
    ws.state.session_id = ws.cookies.get(settings.SESSION_COOKIE_NAME)
    ws.state.checked_at = time.monotonic()  # just checked, to let it in
    user_id = user_id_to_string(user.id)  # the same spelling the recipients use
    mine = sockets.setdefault(user_id, set())
    mine.add(ws)
    try:
        if len(mine) == 1:  # the first tab: they just came online
            await save_presence(user)
        while True:
            try:
                message = await ws.receive_json()
                if not await session_alive(ws):
                    await ws.close(code=SIGNED_OUT)
                    break
                await send(user, message)
            except (ValueError, KeyError, TypeError) as error:
                await ws.send_json({"type": "CHAT_REJECTED", "reason": str(error)})
    except WebSocketDisconnect:
        pass
    finally:
        mine.discard(ws)
        if not mine:  # the last tab closed
            sockets.pop(user_id, None)
            # shielded: a cancelled handler (server shutdown) still records the leave
            await asyncio.shield(save_presence(user))
