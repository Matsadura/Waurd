from datetime import datetime
from typing import Any

from sqlalchemy import BINARY, JSON, TIMESTAMP, BigInteger, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column

from backend.db.base import Base


class AdminAction(Base):
    """One thing a game master did, for the audit log. The names are copied,
    so the entry still reads right after either account is renamed or deleted."""

    __tablename__ = "admin_actions"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    admin_id: Mapped[bytes | None] = mapped_column(
        BINARY(16), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    admin_username: Mapped[str] = mapped_column(String(32), nullable=False)
    # no foreign key: the log outlives a deleted player
    target_id: Mapped[bytes | None] = mapped_column(BINARY(16), nullable=True)
    target_username: Mapped[str | None] = mapped_column(String(32), nullable=True)
    action: Mapped[str] = mapped_column(String(32), nullable=False)
    details: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP, server_default=func.now(), nullable=False
    )
