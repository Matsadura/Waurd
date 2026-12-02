from datetime import datetime

from backend.core.identifiers import user_id_to_string
from pydantic import AliasPath, BaseModel, ConfigDict, Field, field_validator


class MatchResponse(BaseModel):
    """Response payload for match data."""

    model_config = ConfigDict(from_attributes=True)
    id: str = Field(..., description="Unique identifier for the match")
    player1_id: str = Field(..., description="Unique identifier for player 1")
    player2_id: str | None = Field(
        None, description="Unique identifier for player 2 (empty while waiting)"
    )
    # read from the loaded player relationships, so history shows names in one call
    player1_username: str = Field(
        ...,
        validation_alias=AliasPath("player1", "username"),
        description="Player 1's username",
    )
    player2_username: str | None = Field(
        None,
        validation_alias=AliasPath("player2", "username"),
        description="Player 2's username (empty while waiting)",
    )
    time_control_seconds: int = Field(
        ..., description="Time control for the match in seconds"
    )
    status: str = Field(..., description="Current status of the match")
    mode: str = Field(..., description="RANKED, CASUAL or CASUAL_NO_PERKS")
    end_reason: str | None = Field(
        None, description="Reason for match ending (if applicable)"
    )
    winner_id: str | None = Field(
        None, description="Unique identifier for the winner (if applicable)"
    )
    player1_final_hp: int | None = Field(
        None, description="Final health points of player 1 (if applicable)"
    )
    player2_final_hp: int | None = Field(
        None, description="Final health points of player 2 (if applicable)"
    )
    total_turns: int | None = Field(
        None, description="Total number of turns taken in the match"
    )
    duration_seconds: int | None = Field(
        None, description="Total duration of the match in seconds"
    )
    started_at: datetime | None = Field(
        None, description="Timestamp when the match started (if applicable)"
    )
    ended_at: datetime | None = Field(
        None, description="Timestamp when the match ended (if applicable)"
    )
    player1_elo_before: int | None = Field(
        None, description="Player 1's rating before the match (once it ended)"
    )
    player1_elo_after: int | None = Field(
        None, description="Player 1's rating after the match (once it ended)"
    )
    player2_elo_before: int | None = Field(
        None, description="Player 2's rating before the match (once it ended)"
    )
    player2_elo_after: int | None = Field(
        None, description="Player 2's rating after the match (once it ended)"
    )
    # filled by the history endpoints, for the player whose history it is
    best_word: str | None = Field(
        None, description="Their highest-scoring word in this match"
    )
    best_word_score: int | None = Field(
        None, description="That word's damage glyphs added up"
    )

    @field_validator("id", "player1_id", "player2_id", "winner_id", mode="before")
    @classmethod
    def serialize_ids(cls, value: bytes | str | None) -> str | None:
        return None if value is None else user_id_to_string(value)
