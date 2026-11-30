from datetime import datetime

from pydantic import BaseModel, Field

from backend.models.notification import Notification, NotificationKind
from backend.schemas.friendship import FriendUserResponse, friend_user_response
from backend.schemas.pagination import PaginatedResponse


class NotificationResponse(BaseModel):
    id: int
    kind: NotificationKind
    user: FriendUserResponse  # who sent or accepted the request
    request_id: int | None = None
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
        is_read=row.is_read,
        created_at=row.created_at,
    )
