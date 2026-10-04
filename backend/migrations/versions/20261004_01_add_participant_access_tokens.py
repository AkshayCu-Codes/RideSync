"""Add participant access token hashes.

Participants created before this revision are backfilled with an empty hash, which can never
match a presented token, so they must rejoin the ride to receive credentials.

Revision ID: 20261004_01
Revises: 20260831_01
Create Date: 2026-10-04
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "20261004_01"
down_revision: str | Sequence[str] | None = "20260831_01"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "ride_participants",
        sa.Column("access_token_hash", sa.String(length=64), nullable=False, server_default=""),
    )
    op.alter_column("ride_participants", "access_token_hash", server_default=None)


def downgrade() -> None:
    op.drop_column("ride_participants", "access_token_hash")
