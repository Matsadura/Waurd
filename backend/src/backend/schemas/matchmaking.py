import enum
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.game.balance import DEFAULT_TIME_CONTROL, TIME_CONTROLS
from backend.models.match import MatchMode


def _spoken(values: tuple[int, ...]) -> str:
    *rest, last = (str(v) for v in values)
    return f"{', '.join(rest)} or {last}" if rest else last


def check_time_control(time: int) -> int:
    if time not in TIME_CONTROLS:
        raise ValueError(f"Time control must be {_spoken(TIME_CONTROLS)} seconds.")
    return time


class MatchStatusEnum(str, enum.Enum):
    WAITING = "WAITING"
    ACTIVE = "ACTIVE"
    FINISHED = "FINISHED"
    ABANDONED = "ABANDONED"


class QueueStatusEnum(str, enum.Enum):
    QUEUED = "QUEUED"
    CLAIMING = "CLAIMING"
    FOUND = "FOUND"  # paired: waiting for both players to accept
    MATCHED = "MATCHED"
    CANCELLED = "CANCELLED"
    WAITING = "WAITING"
    ACTIVE = "ACTIVE"


class QueueJoinRequest(BaseModel):
    time_control_seconds: int = Field(
        ...,
        description=f"Time control per player in seconds ({_spoken(TIME_CONTROLS)})",
    )
    mode: MatchMode = Field(
        MatchMode.RANKED,
        description="RANKED (perks, Elo), CASUAL (perks, no Elo) or "
        "CASUAL_NO_PERKS (no perks, no Elo, damage glyphs only)",
    )

    @field_validator("time_control_seconds")
    @classmethod
    def validate_time_control(cls, time: int) -> int:
        return check_time_control(time)


class QueueLeaveRequest(BaseModel):
    time_control_seconds: int = Field(
        ...,
        description=f"Time control per player in seconds ({_spoken(TIME_CONTROLS)})",
    )

    @field_validator("time_control_seconds")
    @classmethod
    def validate_time_control(cls, time: int) -> int:
        return check_time_control(time)


class MatchmakingOverviewResponse(BaseModel):
    players_online: int = Field(..., description="Players with the app open")
    typical_wait_seconds: dict[MatchMode, int | None] = Field(
        ...,
        description="Median wait of each mode's recent matches; null before any",
    )


class QueueTicketResponse(BaseModel):
    ticket_id: str
    user_id: str
    time_control_seconds: int
    mode: MatchMode = MatchMode.RANKED
    status: QueueStatusEnum
    queued_at: datetime
    matched_match_id: str | None = None
    elo: int | None = None
    # FOUND only: the ready check. The opponent stays anonymous until both accept.
    ready_deadline: datetime | None = None
    you_accepted: bool | None = None
    opponent_accepted: bool | None = None

    model_config = ConfigDict(from_attributes=True)


class CustomMatchCreateRequest(BaseModel):
    time_control_seconds: int = Field(
        DEFAULT_TIME_CONTROL, description=f"{_spoken(TIME_CONTROLS)} seconds"
    )
    # no Elo between friends, so it can't be farmed
    mode: MatchMode = Field(
        MatchMode.CASUAL, description="CASUAL or CASUAL_NO_PERKS; never ranked"
    )

    @field_validator("mode")
    @classmethod
    def validate_mode(cls, mode: MatchMode) -> MatchMode:
        if mode == MatchMode.RANKED:
            raise ValueError("Private matches are casual: CASUAL or CASUAL_NO_PERKS.")
        return mode

    @field_validator("time_control_seconds")
    @classmethod
    def validate_time_control(cls, time: int) -> int:
        return check_time_control(time)


class MatchPlayerResponse(BaseModel):
    id: str
    username: str
    avatar_url: str | None = None

    model_config = ConfigDict(from_attributes=True)


class ChallengeRequest(CustomMatchCreateRequest):
    """A private duel offered to one player: a friend, or someone you've
    already played. They get a MATCH_CHALLENGE notification with the code."""

    user_id: str = Field(..., description="Who to challenge")


class CustomMatchResponse(BaseModel):
    id: str
    invite_code: str | None
    status: MatchStatusEnum
    time_control_seconds: int
    mode: MatchMode
    is_private: bool = False
    creator: MatchPlayerResponse
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class JoinMatchRequest(BaseModel):
    invite_code: str = Field(
        ...,
        min_length=6,
        max_length=6,
        description="6-character uppercase invite code",
    )


class MatchDetailResponse(BaseModel):
    id: str
    invite_code: str | None = None
    status: MatchStatusEnum
    time_control_seconds: int
    mode: MatchMode
    player1: MatchPlayerResponse
    player2: MatchPlayerResponse | None = None
    winner_id: str | None = None
    end_reason: str | None = None
    player1_final_hp: int | None = None
    player2_final_hp: int | None = None
    player1_elo_before: int | None = None
    player1_elo_after: int | None = None
    player2_elo_before: int | None = None
    player2_elo_after: int | None = None
    total_turns: int = 0
    duration_seconds: int = 0
    started_at: datetime | None = None
    ended_at: datetime | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class MatchCastResponse(BaseModel):
    id: str
    match_id: str
    turn_number: int
    player_id: str
    word_played: str
    glyphs_payload: dict[str, Any] = Field(default_factory=dict)
    status_effects_applied: dict[str, Any] | None = None
    damage_dealt: int = 0
    defense_gained: int = 0
    heal_amount: int = 0
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ResultSideResponse(BaseModel):
    """One player's side of a finished match."""

    player: MatchPlayerResponse
    final_hp: int | None = None
    elo_before: int | None = None
    elo_after: int | None = None
    words_cast: int
    damage_dealt: int = Field(
        ..., description="HP the opponent lost to this player's words"
    )
    # None for matches that ended before these were saved
    time_left_seconds: int | None = Field(
        None, description="Left on their clock at the end"
    )
    perks_used: int | None = None


class WordOfTheDuelResponse(BaseModel):
    word: str
    score: int = Field(..., description="The word's damage glyphs added up")
    turn_number: int
    player_id: str
    personal_best: bool = Field(
        ..., description="It's yours and still your highest-scoring word ever"
    )


class LevelProgressResponse(BaseModel):
    xp_gained: int = Field(..., description="From the result and any achievement")
    xp_before: int
    xp_after: int
    level_before: int
    level_after: int
    xp_into_level: int = Field(..., description="XP earned since reaching level_after")
    xp_for_next_level: int = Field(..., description="XP from level_after to the next")


class AchievementProgressResponse(BaseModel):
    id: str
    name: str
    description: str
    xp_reward: int
    reward_perk_id: str | None = None
    target_value: int
    progress_before: int
    progress_after: int
    completed: bool = Field(..., description="This match completed it")


class MatchResultResponse(BaseModel):
    """Everything the result screen shows, from the signed-in player's side."""

    match_id: str
    mode: MatchMode
    end_reason: str | None = None
    winner_id: str | None = None
    you_won: bool
    total_turns: int
    duration_seconds: int
    time_control_seconds: int
    you: ResultSideResponse
    opponent: ResultSideResponse
    word_of_the_duel: WordOfTheDuelResponse | None = None
    # None for matches that ended before these were saved
    progress: LevelProgressResponse | None = None
    achievements: list[AchievementProgressResponse] = Field(
        default_factory=list, description="Achievements this match moved forward"
    )
