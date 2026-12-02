"""challenges: a private duel offered to one player, as a notification

Revision ID: d2b7f4a9c1e6
Revises: c5a1e8f2d913
Create Date: 2026-12-02 15:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d2b7f4a9c1e6"
down_revision: Union[str, Sequence[str], None] = "c5a1e8f2d913"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

OLD_KINDS = ("FRIEND_REQUEST", "FRIEND_ACCEPTED")
NEW_KINDS = (*OLD_KINDS, "MATCH_CHALLENGE", "CHALLENGE_DECLINED")


def upgrade() -> None:
    op.alter_column(
        "notifications",
        "kind",
        existing_type=sa.Enum(*OLD_KINDS, name="notificationkind"),
        type_=sa.Enum(*NEW_KINDS, name="notificationkind"),
        existing_nullable=False,
    )
    op.add_column(
        "notifications", sa.Column("match_id", sa.BINARY(length=16), nullable=True)
    )
    op.create_foreign_key(
        "fk_notifications_match_id",
        "notifications",
        "matches",
        ["match_id"],
        ["id"],
        ondelete="CASCADE",
    )


def downgrade() -> None:
    op.execute(
        "DELETE FROM notifications"
        " WHERE kind IN ('MATCH_CHALLENGE', 'CHALLENGE_DECLINED')"
    )
    op.drop_constraint("fk_notifications_match_id", "notifications", type_="foreignkey")
    op.drop_column("notifications", "match_id")
    op.alter_column(
        "notifications",
        "kind",
        existing_type=sa.Enum(*NEW_KINDS, name="notificationkind"),
        type_=sa.Enum(*OLD_KINDS, name="notificationkind"),
        existing_nullable=False,
    )
