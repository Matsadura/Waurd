from datetime import datetime
from typing import Any, Literal

from backend.core.identifiers import user_id_to_string
from backend.models.chat import ChannelType
from backend.models.match import MatchMode, MatchStatus
from backend.models.user import OAuthProvider, UserRole
from backend.schemas.user import UserResponse
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class AdminUserResponse(UserResponse):
    """What a game master sees about a user."""

    oauth_provider: OAuthProvider
    two_factor_enabled: bool
    is_online: bool
    last_seen_at: datetime | None = None
    suspended_until: datetime | None = Field(
        None, description="Set while suspended; 9999-12-31 means until lifted"
    )
    suspension_reason: str | None = None


class AdminUserDetailResponse(AdminUserResponse):
    login_failures: int = Field(
        0, description="Wrong passwords counted toward the sign-in lockout"
    )
    login_locked: bool = Field(False, description="Sign-in is locked out right now")


class AdminUserListResponse(BaseModel):
    users: list[AdminUserResponse]
    total: int = Field(..., description="Matching users across all pages")


class AdminUserUpdateRequest(BaseModel):
    """Fields a game master may change; omitted fields stay as they are."""

    model_config = ConfigDict(str_strip_whitespace=True)
    username: str | None = Field(None, min_length=3, max_length=32)
    email: EmailStr | None = None
    avatar_url: str | None = Field(None, max_length=512)
    role: UserRole | None = None


class SuspendRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    reason: str = Field(..., min_length=1, max_length=255)
    days: int | None = Field(
        None, ge=1, le=3650, description="Leave out to suspend until lifted"
    )


UserSort = Literal["newest", "oldest", "username", "last_seen"]


class AdminStatsResponse(BaseModel):
    players: int
    online: int
    game_masters: int
    suspended: int
    live_matches: int = Field(..., description="ACTIVE matches")
    matches_today: int = Field(..., description="Finished since midnight UTC")
    new_players_week: int = Field(..., description="Joined in the last 7 days")


class AdminMatchResponse(BaseModel):
    id: str
    status: MatchStatus
    player1_id: str
    player1_username: str
    player2_id: str | None = None
    player2_username: str | None = None
    time_control_seconds: int
    mode: MatchMode
    created_at: datetime
    started_at: datetime | None = None
    live: bool = Field(..., description="Being played on this server right now")
    turn: int | None = Field(None, description="The live game's turn")


class AdminMatchListResponse(BaseModel):
    matches: list[AdminMatchResponse]
    total: int


class AdminChatMessageResponse(BaseModel):
    id: int
    channel: ChannelType
    sender_id: str
    sender_username: str
    receiver_id: str | None = None
    receiver_username: str | None = None
    match_id: str | None = None
    text: str
    created_at: datetime


class AdminChatListResponse(BaseModel):
    messages: list[AdminChatMessageResponse]
    total: int


class AdminActionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    admin_id: str | None = None
    admin_username: str
    target_id: str | None = None
    target_username: str | None = None
    action: str
    details: dict[str, Any] | None = None
    created_at: datetime

    @field_validator("admin_id", "target_id", mode="before")
    @classmethod
    def serialize_id(cls, value: bytes | str | None) -> str | None:
        return None if value is None else user_id_to_string(value)


class AdminActionListResponse(BaseModel):
    actions: list[AdminActionResponse]
    total: int
