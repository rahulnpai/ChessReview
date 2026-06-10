"""add moves.motifs column

Revision ID: 0002_move_motifs
Revises: 0001_initial
Create Date: 2026-06-09

Adds a JSON ``motifs`` column to ``moves`` to store the tactical motifs the
review logic detects per move (fork, pin, skewer, ...).
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_move_motifs"
down_revision: str | None = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("moves") as batch:
        batch.add_column(sa.Column("motifs", sa.JSON(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("moves") as batch:
        batch.drop_column("motifs")
