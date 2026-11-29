"""Suspended accounts: a game master blocks sign-in until a date, with a reason."""

from datetime import UTC, datetime

from backend.core.exceptions import ForbiddenException
from backend.models.user import User

# "Until lifted": the far end of what a DATETIME holds
INDEFINITELY = datetime(9999, 12, 31)


def now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)  # naive UTC, as stored


def is_suspended(user: User) -> bool:
    return user.suspended_until is not None and user.suspended_until > now()


def ensure_not_suspended(user: User) -> None:
    """Refuse a suspended account, saying until when and why."""
    if not is_suspended(user):
        return
    until = (
        "until a game master lifts it"
        if user.suspended_until == INDEFINITELY
        else f"until {user.suspended_until:%b %d, %Y %H:%M} UTC"
    )
    reason = f" Reason: {user.suspension_reason}" if user.suspension_reason else ""
    raise ForbiddenException(f"This account is suspended {until}.{reason}")
