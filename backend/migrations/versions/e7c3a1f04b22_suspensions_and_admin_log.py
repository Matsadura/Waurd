"""account suspensions and the game master audit log

Revision ID: e7c3a1f04b22
Revises: d41e7a9c2b10
Create Date: 2026-11-29 18:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "e7c3a1f04b22"
down_revision: Union[str, Sequence[str], None] = "d41e7a9c2b10"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("users", sa.Column("suspended_until", sa.DateTime(), nullable=True))
    op.add_column(
        "users", sa.Column("suspension_reason", sa.String(length=255), nullable=True)
    )
    op.create_table(
        "admin_actions",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("admin_id", sa.BINARY(length=16), nullable=True),
        sa.Column("admin_username", sa.String(length=32), nullable=False),
        sa.Column("target_id", sa.BINARY(length=16), nullable=True),
        sa.Column("target_username", sa.String(length=32), nullable=True),
        sa.Column("action", sa.String(length=32), nullable=False),
        sa.Column("details", sa.JSON(), nullable=True),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["admin_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("admin_actions")
    op.drop_column("users", "suspension_reason")
    op.drop_column("users", "suspended_until")
