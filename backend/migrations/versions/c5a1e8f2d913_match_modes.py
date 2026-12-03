"""match modes: ranked, casual and casual without perks

Revision ID: c5a1e8f2d913
Revises: b3e9c1d7a245
Create Date: 2026-12-02 12:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c5a1e8f2d913"
down_revision: Union[str, Sequence[str], None] = "b3e9c1d7a245"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # every match so far was ranked
    op.add_column(
        "matches",
        sa.Column(
            "mode",
            sa.Enum("RANKED", "CASUAL", "CASUAL_NO_PERKS", name="matchmode"),
            server_default="RANKED",
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column("matches", "mode")
