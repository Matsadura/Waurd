from datetime import datetime

from pydantic import BaseModel, Field

from backend.core.identifiers import user_id_to_string
from backend.models.match import MatchMode
from backend.models.notification import Notification, NotificationKind
from backend.schemas.friendship import FriendUserResponse, friend_user_response
from backend.schemas.pagination import PaginatedResponse


class ChallengeInfo(BaseModel):
    """The lobby a MATCH_CHALLENGE invites you to: join it with the code."""

    match_id: str
    invite_code: str
    time_control_seconds: int
    mode: MatchMode


class NotificationResponse(BaseModel):
    id: int
    kind: NotificationKind
    user: FriendUserResponse  # who sent or accepted the request, or challenged you
    request_id: int | None = None
    challenge: ChallengeInfo | None = None  # MATCH_CHALLENGE only
    is_read: bool
    created_at: datetime


class NotificationPage(PaginatedResponse[NotificationResponse]):
    unread: int  # across every page


class MarkReadRequest(BaseModel):
    up_to: int = Field(..., ge=1, description="Mark this one and every older one")


class UnreadResponse(BaseModel):
    unread: int


def notification_response(row: Notification, friend: bool) -> NotificationResponse:
    return NotificationResponse(
        id=row.id,
        kind=row.kind,
        user=friend_user_response(row.actor, presence=friend),
        request_id=row.request_id,
        challenge=None
        if row.match is None
        else ChallengeInfo(
            match_id=user_id_to_string(row.match.id),
            invite_code=row.match.invite_code or "",
            time_control_seconds=row.match.time_control_seconds,
            mode=row.match.mode,
        ),
        is_read=row.is_read,
        created_at=row.created_at,
    )
