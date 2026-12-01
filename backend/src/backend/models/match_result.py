from typing import Any

from sqlalchemy import BINARY, JSON, ForeignKey, Integer
from sqlalchemy.orm import Mapped, mapped_column

from backend.db.base import Base


class MatchResult(Base):
    """What a finished match gave one of its players, kept for the result
    screen: XP before and after (achievement XP included), time left on their
    clock, perks used, and the achievements it moved forward. Elo before and
    after are on the match row."""

    __tablename__ = "match_results"

    match_id: Mapped[bytes] = mapped_column(
        BINARY(16), ForeignKey("matches.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[bytes] = mapped_column(
        BINARY(16), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    xp_before: Mapped[int] = mapped_column(Integer, nullable=False)
    xp_after: Mapped[int] = mapped_column(Integer, nullable=False)
    time_left_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    perks_used: Mapped[int] = mapped_column(Integer, nullable=False)
    # [{"id": "wordsmith", "before": 24, "after": 25}], only the ones that moved
    achievements: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
