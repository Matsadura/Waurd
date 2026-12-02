import uuid
from typing import Literal

from backend.api.dependencies.auth import get_current_user
from backend.core.exceptions import (
    BadRequestException,
    EntityNotFoundException,
)
from backend.core.identifiers import parse_user_id
from backend.core.identifiers import user_id_to_string as bytes_to_str
from backend.db.session import get_db
from backend.models.friendship import Friendship, FriendshipStatus
from backend.models.notification import Notification, NotificationKind
from backend.models.user import User
from backend.repositories.friendship import FriendshipRepository
from backend.repositories.user import UserRepository
from backend.schemas.friendship import (
    FriendRequestCreate,
    FriendListItem,
    FriendRequestUpdate,
    FriendshipResponse,
    PendingRequestResponse,
    RequestAction,
    friend_user_response,
)
from backend.schemas.pagination import PaginatedResponse
from backend.ws.chat_ws import notify_friend_accepted, notify_friend_request, player
from backend.models.match import Match, MatchStatus
from backend.ws import match_ws
from fastapi import APIRouter, BackgroundTasks, Depends, Query, status
from fastapi.responses import JSONResponse
from sqlalchemy import delete, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/friends", tags=["Friendships & Social"])


@router.get(
    "",
    response_model=PaginatedResponse[FriendListItem],
    status_code=status.HTTP_200_OK,
    summary="List accepted friends",
)
async def get_friends(
    page: int = Query(1, ge=1, description="Page number (1-indexed)"),
    size: int = Query(20, ge=1, le=100, description="Friends per page"),
    q: str | None = Query(
        None,
        min_length=1,
        max_length=32,
        description="Only friends whose username contains this (any case)",
    ),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
):
    """Friends, online ones first, then by username. ?q= searches usernames
    across every page; total and pages count only the matches. in_match says
    who is playing a duel right now."""
    repo = FriendshipRepository(db)
    skip = (page - 1) * size
    friends, total = await repo.get_accepted_friends(
        current_user.id, skip=skip, limit=size, query=q
    )

    ids = [friend.id for friend in friends]
    playing: dict[bytes, str] = {}  # friend id -> their active match id
    if ids:
        rows = await db.execute(
            select(Match.id, Match.player1_id, Match.player2_id).where(
                Match.status == MatchStatus.ACTIVE,
                or_(Match.player1_id.in_(ids), Match.player2_id.in_(ids)),
            )
        )
        for match_id, player1, player2 in rows:
            for player in (player1, player2):
                playing[player] = str(uuid.UUID(bytes=match_id))

    items = []
    for friend in friends:
        live = match_ws.matches.get(playing.get(friend.id, ""))
        items.append(
            FriendListItem(
                **friend_user_response(friend).model_dump(),
                in_match=friend.id in playing,
                match_turn=live.turn if live is not None and live.turn > 0 else None,
            )
        )
    return PaginatedResponse.create(items=items, total=total, page=page, size=size)


@router.get(
    "/requests",
    response_model=PaginatedResponse[PendingRequestResponse],
    status_code=status.HTTP_200_OK,
    summary="List pending incoming or outgoing friend requests",
)
async def get_pending_requests(
    direction: Literal["incoming", "outgoing"] = Query(
        "incoming", description="Filter by incoming or outgoing requests"
    ),
    page: int = Query(1, ge=1, description="Page number (1-indexed)"),
    size: int = Query(20, ge=1, le=100, description="Requests per page"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
):
    repo = FriendshipRepository(db)
    skip = (page - 1) * size
    rows, total = await repo.get_pending_requests_by_direction(
        current_user.id, direction=direction, skip=skip, limit=size
    )

    items = [
        PendingRequestResponse(
            **friend_user_response(user).model_dump(),
            request_id=friendship.id,
            requested_at=friendship.created_at,
        )
        for user, friendship in rows
    ]
    return PaginatedResponse.create(items=items, total=total, page=page, size=size)


@router.post(
    "/requests",
    response_model=FriendshipResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Send a friend request",
)
async def send_friend_request(
    payload: FriendRequestCreate,
    background: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
):
    user_repo = UserRepository(db)
    target_user: User | None = None

    if payload.target_user_id:
        target_bytes = parse_user_id(payload.target_user_id)
        target_user = await user_repo.get_by_id(target_bytes)
    elif payload.username:
        target_user = await user_repo.get_by_username(payload.username)

    if not target_user:
        raise EntityNotFoundException("Target user not found")

    if target_user.id == current_user.id:
        raise BadRequestException("Cannot send a friend request to yourself")

    friend_repo = FriendshipRepository(db)
    existing = await friend_repo.get_by_users(current_user.id, target_user.id)
    if existing:
        raise BadRequestException(
            f"Friendship relationship already exists with status: {existing.status.value}"
        )

    friendship_instance = Friendship(
        requester_id=current_user.id,
        addressee_id=target_user.id,
        status=FriendshipStatus.PENDING,
    )
    friendship = await friend_repo.create(friendship_instance)
    note = Notification(
        user_id=target_user.id,
        kind=NotificationKind.FRIEND_REQUEST,
        actor_id=current_user.id,
        request_id=friendship.id,
    )
    db.add(note)
    await db.flush()
    # runs after the response, so after the commit: the request is in the lists
    background.add_task(
        notify_friend_request,
        note.id,
        friendship.id,
        player(current_user),
        target_user.id,
    )

    return FriendshipResponse(
        id=friendship.id,
        requester_id=bytes_to_str(friendship.requester_id),
        addressee_id=bytes_to_str(friendship.addressee_id),
        status=friendship.status,
        created_at=friendship.created_at,
        updated_at=friendship.updated_at,
    )


@router.patch(
    "/requests/{request_id}",
    response_model=FriendshipResponse,
    status_code=status.HTTP_200_OK,
    summary="Accept or decline an incoming friend request",
)
async def handle_friend_request(
    request_id: int,
    payload: FriendRequestUpdate,
    background: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
):
    friend_repo = FriendshipRepository(db)
    friendship = await friend_repo.get_by_id(request_id)

    if not friendship or friendship.addressee_id != current_user.id:
        raise EntityNotFoundException(
            "Friend request not found or not addressed to you"
        )

    if friendship.status != FriendshipStatus.PENDING:
        raise BadRequestException(
            f"Cannot process request with status: {friendship.status.value}"
        )

    if payload.action == RequestAction.DECLINE:
        await friend_repo.delete(friendship)
        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content={"detail": "Friend request declined and removed"},
        )

    updated = await friend_repo.update(
        friendship, {"status": FriendshipStatus.ACCEPTED}
    )
    # answered, so the request's own notification is no longer news
    await db.execute(
        update(Notification)
        .where(
            Notification.request_id == updated.id,
            Notification.user_id == current_user.id,
        )
        .values(is_read=True)
    )
    note = Notification(
        user_id=updated.requester_id,
        kind=NotificationKind.FRIEND_ACCEPTED,
        actor_id=current_user.id,
        request_id=updated.id,
    )
    db.add(note)
    await db.flush()
    background.add_task(
        notify_friend_accepted,
        note.id,
        updated.id,
        player(current_user),
        updated.requester_id,
    )

    return FriendshipResponse(
        id=updated.id,
        requester_id=bytes_to_str(updated.requester_id),
        addressee_id=bytes_to_str(updated.addressee_id),
        status=updated.status,
        created_at=updated.created_at,
        updated_at=updated.updated_at,
    )


@router.delete(
    "/requests/{request_id}",
    status_code=status.HTTP_200_OK,
    summary="Withdraw a friend request you sent",
)
async def withdraw_friend_request(
    request_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
):
    """Only the sender can withdraw, and only while the request is pending;
    the recipient declines with PATCH instead."""
    friend_repo = FriendshipRepository(db)
    friendship = await friend_repo.get_by_id(request_id)

    if (
        not friendship
        or friendship.requester_id != current_user.id
        or friendship.status != FriendshipStatus.PENDING
    ):
        raise EntityNotFoundException("Pending friend request you sent not found")

    await friend_repo.delete(friendship)
    return {"detail": "Friend request withdrawn"}


@router.delete(
    "/{friend_id}",
    status_code=status.HTTP_200_OK,
    summary="Remove an accepted friend from friend list",
)
async def remove_friend(
    friend_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
):
    target_bytes = parse_user_id(friend_id)
    friend_repo = FriendshipRepository(db)
    friendship = await friend_repo.get_by_users(current_user.id, target_bytes)

    if not friendship or friendship.status != FriendshipStatus.ACCEPTED:
        raise EntityNotFoundException("Accepted friend relationship not found")

    await friend_repo.delete(friendship)
    return {"detail": "Friend successfully removed"}


@router.post(
    "/block/{target_user_id}",
    response_model=FriendshipResponse,
    status_code=status.HTTP_200_OK,
    summary="Block a user",
)
async def block_user(
    target_user_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
):
    target_bytes = parse_user_id(target_user_id)

    if target_bytes == current_user.id:
        raise BadRequestException("Cannot block yourself")

    if not await UserRepository(db).get_by_id(target_bytes):
        raise EntityNotFoundException("Target user not found")

    friend_repo = FriendshipRepository(db)
    existing = await friend_repo.get_by_users(current_user.id, target_bytes)

    if existing:
        if (
            existing.status == FriendshipStatus.BLOCKED
            and existing.requester_id != current_user.id
        ):
            raise BadRequestException("Cannot block this user")

        # the row lives on as the block: drop what it said about a friendship
        await db.execute(
            delete(Notification).where(Notification.request_id == existing.id)
        )
        updated = await friend_repo.update(
            existing,
            {
                "status": FriendshipStatus.BLOCKED,
                "requester_id": current_user.id,
                "addressee_id": target_bytes,
            },
        )
        return FriendshipResponse(
            id=updated.id,
            requester_id=bytes_to_str(updated.requester_id),
            addressee_id=bytes_to_str(updated.addressee_id),
            status=updated.status,
            created_at=updated.created_at,
            updated_at=updated.updated_at,
        )

    created = await friend_repo.create(
        Friendship(
            requester_id=current_user.id,
            addressee_id=target_bytes,
            status=FriendshipStatus.BLOCKED,
        )
    )

    return FriendshipResponse(
        id=created.id,
        requester_id=bytes_to_str(created.requester_id),
        addressee_id=bytes_to_str(created.addressee_id),
        status=created.status,
        created_at=created.created_at,
        updated_at=created.updated_at,
    )


@router.delete(
    "/block/{target_user_id}",
    status_code=status.HTTP_200_OK,
    summary="Unblock a previously blocked user",
)
async def unblock_user(
    target_user_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
):
    target_bytes = parse_user_id(target_user_id)
    friend_repo = FriendshipRepository(db)
    existing = await friend_repo.get_by_users(current_user.id, target_bytes)

    if (
        not existing
        or existing.status != FriendshipStatus.BLOCKED
        or existing.requester_id != current_user.id
    ):
        raise EntityNotFoundException("Blocked user record not found")

    await friend_repo.delete(existing)
    return {"detail": "User successfully unblocked"}
