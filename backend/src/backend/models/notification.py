import enum
from datetime import datetime

from sqlalchemy import (
    BINARY,
    TIMESTAMP,
    BigInteger,
    Boolean,
    Enum,
    ForeignKey,
    Index,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.db.base import Base
from backend.models.match import Match
from backend.models.user import User


class NotificationKind(str, enum.Enum):
    FRIEND_REQUEST = "FRIEND_REQUEST"
    FRIEND_ACCEPTED = "FRIEND_ACCEPTED"
    MATCH_CHALLENGE = "MATCH_CHALLENGE"  # a private duel waiting for this player
    CHALLENGE_DECLINED = "CHALLENGE_DECLINED"  # to the challenger; the lobby is closed


class Notification(Base):
    """Something another player did that concerns this one. The chat socket
    pushes it live; this row is what's left for a player who was away."""

    __tablename__ = "notifications"
    __table_args__ = (Index("ix_notifications_user_id_id", "user_id", "id"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[bytes] = mapped_column(  # who it's for
        BINARY(16), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    kind: Mapped[NotificationKind] = mapped_column(
        Enum(NotificationKind), nullable=False
    )
    actor_id: Mapped[bytes] = mapped_column(  # who did it
        BINARY(16), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    # declined, withdrawn or unfriended: the notification goes with the request
    request_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("friendships.id", ondelete="CASCADE"), nullable=True
    )
    # a challenge's lobby; it stops being listed once the lobby isn't WAITING
    match_id: Mapped[bytes | None] = mapped_column(
        BINARY(16), ForeignKey("matches.id", ondelete="CASCADE"), nullable=True
    )
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP, server_default=func.now(), nullable=False
    )

    actor: Mapped[User] = relationship(User, foreign_keys=[actor_id])
    match: Mapped[Match | None] = relationship(Match, foreign_keys=[match_id])
