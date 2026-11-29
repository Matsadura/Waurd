"""one friendship row per pair of users, in either direction

Revision ID: d41e7a9c2b10
Revises: b5f89c753bec
Create Date: 2026-11-29 12:00:00.000000

"""

from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d41e7a9c2b10"
down_revision: Union[str, Sequence[str], None] = "b5f89c753bec"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Two players who asked each other at the same moment got two rows, A->B
    # and B->A; keep the older one so the index below can be created.
    op.execute(
        "DELETE newer FROM friendships newer "
        "JOIN friendships older "
        "ON newer.requester_id = older.addressee_id "
        "AND newer.addressee_id = older.requester_id "
        "AND newer.id > older.id"
    )
    # MySQL 8 functional index: the pair in sorted order, whoever asked first
    op.execute(
        "CREATE UNIQUE INDEX uq_friendship_pair ON friendships "
        "((LEAST(requester_id, addressee_id)), (GREATEST(requester_id, addressee_id)))"
    )


def downgrade() -> None:
    op.drop_index("uq_friendship_pair", table_name="friendships")
