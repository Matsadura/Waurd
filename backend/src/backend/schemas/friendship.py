import enum
from datetime import datetime

from backend.core.identifiers import user_id_to_string
from backend.models.friendship import FriendshipStatus
from backend.models.user import User
from pydantic import BaseModel, ConfigDict, Field, model_validator


class FriendUserResponse(BaseModel):
    id: str = Field(..., description="User UUID string")
    username: str
    avatar_url: str | None = None
    is_online: bool | None = None  # None: only friends see presence
    last_seen_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class FriendListItem(FriendUserResponse):
    """A friend in GET /friends, with whether they're playing right now."""

    in_match: bool = False
    match_turn: int | None = Field(
        None, description="The live game's turn, while it runs on this server"
    )


def friend_user_response(user: User, presence: bool = True) -> FriendUserResponse:
    """presence=False for a player who isn't a friend: like public profiles,
    whether they're online stays hidden."""
    return FriendUserResponse(
        id=user_id_to_string(user.id),
        username=user.username,
        avatar_url=user.avatar_url,
        is_online=user.is_online if presence else None,
        last_seen_at=user.last_seen_at if presence else None,
    )


class PendingRequestResponse(FriendUserResponse):
    """The other player in a pending request, plus the request to act on."""

    request_id: int = Field(
        ...,
        description="Use with PATCH (accept/decline, incoming) or "
        "DELETE (withdraw, outgoing) /friends/requests/{request_id}",
    )
    requested_at: datetime


class FriendshipResponse(BaseModel):
    id: int
    requester_id: str
    addressee_id: str
    status: FriendshipStatus
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class FriendRequestCreate(BaseModel):
    target_user_id: str | None = Field(None, description="Target user UUID string")
    username: str | None = Field(None, description="Target username")

    @model_validator(mode="after")
    def validate_target(self):
        if not self.target_user_id and not self.username:
            raise ValueError("Provide a target user ID or username.")
        return self


class RequestAction(str, enum.Enum):
    ACCEPT = "ACCEPTED"
    DECLINE = "DECLINED"


class FriendRequestUpdate(BaseModel):
    action: RequestAction


class FriendListResponse(BaseModel):
    """Response schema for GET /friends."""

    friends: list[FriendUserResponse]


class PendingRequestsResponse(BaseModel):
    """Response schema for pending friend requests."""

    incoming: list[FriendUserResponse]
    outgoing: list[FriendUserResponse]
