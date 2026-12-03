from backend.api.dependencies.auth import get_current_user
from backend.db.session import get_db
from backend.models.match import Match, MatchStatus
from backend.models.notification import Notification, NotificationKind
from backend.models.user import User
from backend.repositories.friendship import FriendshipRepository
from backend.schemas.notification import (
    MarkReadRequest,
    NotificationPage,
    UnreadResponse,
    notification_response,
)
from backend.schemas.pagination import PaginatedResponse
from fastapi import APIRouter, Depends, Query
from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

router = APIRouter(prefix="/notifications", tags=["Notifications"])


# A challenge is listed only while its lobby still waits: once joined,
# cancelled or expired it's gone, with nothing to clean up.
STILL_OPEN = or_(
    Notification.kind != NotificationKind.MATCH_CHALLENGE,
    Notification.match_id.in_(
        select(Match.id).where(Match.status == MatchStatus.WAITING)
    ),
)


async def count_unread(db: AsyncSession, user_id: bytes) -> int:
    return (
        await db.execute(
            select(func.count())
            .select_from(Notification)
            .where(
                Notification.user_id == user_id,
                Notification.is_read.is_(False),
                STILL_OPEN,
            )
        )
    ).scalar_one()


@router.get(
    "",
    response_model=NotificationPage,
    summary="Your notifications, newest first, and how many are unread",
)
async def list_notifications(
    page: int = Query(1, ge=1, description="Page number (1-indexed)"),
    size: int = Query(20, ge=1, le=100, description="Notifications per page"),
    kind: list[NotificationKind] | None = Query(
        None, description="Only these kinds; repeat for several"
    ),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
):
    mine = and_(Notification.user_id == current_user.id, STILL_OPEN)
    if kind:
        mine = and_(mine, Notification.kind.in_(kind))
    total = (
        await db.execute(select(func.count()).select_from(Notification).where(mine))
    ).scalar_one()
    rows = (
        await db.scalars(
            select(Notification)
            .options(selectinload(Notification.actor), selectinload(Notification.match))
            .where(mine)
            .order_by(Notification.id.desc())
            .offset((page - 1) * size)
            .limit(size)
        )
    ).all()
    friends = set(await FriendshipRepository(db).accepted_friend_ids(current_user.id))
    base = PaginatedResponse.create(
        items=[notification_response(row, row.actor_id in friends) for row in rows],
        total=total,
        page=page,
        size=size,
    )
    return NotificationPage(
        **dict(base), unread=await count_unread(db, current_user.id)
    )


@router.post(
    "/read",
    response_model=UnreadResponse,
    summary="Mark a notification and every older one as read",
)
async def mark_read(
    payload: MarkReadRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
):
    """Up to an id rather than all: one that arrived after the player looked
    stays unread."""
    await db.execute(
        update(Notification)
        .where(
            Notification.user_id == current_user.id,
            Notification.id <= payload.up_to,
            Notification.is_read.is_(False),
        )
        .values(is_read=True)
    )
    return UnreadResponse(unread=await count_unread(db, current_user.id))
