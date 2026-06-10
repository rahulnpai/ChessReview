"""add generated_puzzles.solution_san and explanation

Revision ID: 0003_puzzle_explanation
Revises: 0002_move_motifs
Create Date: 2026-06-09

Stores the human-readable SAN solution line and a deterministic explanation
for each generated puzzle.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_puzzle_explanation"
down_revision: str | None = "0002_move_motifs"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("generated_puzzles") as batch:
        batch.add_column(sa.Column("solution_san", sa.JSON(), nullable=True))
        batch.add_column(sa.Column("explanation", sa.Text(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("generated_puzzles") as batch:
        batch.drop_column("explanation")
        batch.drop_column("solution_san")
