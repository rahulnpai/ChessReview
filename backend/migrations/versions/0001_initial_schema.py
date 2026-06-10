"""initial schema

Revision ID: 0001_initial
Revises:
Create Date: 2026-06-09

Baseline schema: openings, games, analyses, moves, engine_cache,
generated_reports, generated_puzzles, user_preferences. Tables are created in
FK-dependency order. Constraint names follow the project naming convention so
future autogenerate runs diff cleanly. ``batch_alter_table`` is unnecessary
here (pure CREATEs) but env.py runs in batch mode for later ALTERs.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # ── openings ─────────────────────────────────────────────────
    op.create_table(
        "openings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("eco", sa.String(length=3), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("variation", sa.String(length=255), nullable=True),
        sa.Column("moves", sa.Text(), nullable=True),
        sa.Column("fen", sa.String(length=120), nullable=False),
        sa.Column("ply_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_openings"),
        sa.UniqueConstraint("fen", name="uq_openings_fen"),
    )
    op.create_index("ix_openings_eco", "openings", ["eco"])
    op.create_index("ix_openings_name", "openings", ["name"])

    # ── games ────────────────────────────────────────────────────
    op.create_table(
        "games",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("white_name", sa.String(length=120), nullable=True),
        sa.Column("black_name", sa.String(length=120), nullable=True),
        sa.Column("white_rating", sa.Integer(), nullable=True),
        sa.Column("black_rating", sa.Integer(), nullable=True),
        sa.Column("white_title", sa.String(length=10), nullable=True),
        sa.Column("black_title", sa.String(length=10), nullable=True),
        sa.Column("event", sa.String(length=255), nullable=True),
        sa.Column("site", sa.String(length=255), nullable=True),
        sa.Column("round", sa.String(length=50), nullable=True),
        sa.Column("date_played", sa.String(length=20), nullable=True),
        sa.Column("result", sa.String(length=10), nullable=True),
        sa.Column("time_control", sa.String(length=50), nullable=True),
        sa.Column("eco", sa.String(length=3), nullable=True),
        sa.Column("opening_name", sa.String(length=255), nullable=True),
        sa.Column("opening_id", sa.Integer(), nullable=True),
        sa.Column("ply_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("pgn_raw", sa.Text(), nullable=False),
        sa.Column("pgn_hash", sa.String(length=64), nullable=False),
        sa.Column("source", sa.String(length=30), nullable=False, server_default="import"),
        sa.Column("imported_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_games"),
        sa.ForeignKeyConstraint(
            ["opening_id"], ["openings.id"],
            name="fk_games_opening_id_openings", ondelete="SET NULL",
        ),
        sa.UniqueConstraint("pgn_hash", name="uq_games_pgn_hash"),
        sa.CheckConstraint(
            "result IN ('1-0', '0-1', '1/2-1/2', '*') OR result IS NULL",
            name="result_valid",
        ),
    )
    op.create_index("ix_games_imported_at", "games", ["imported_at"])
    op.create_index("ix_games_white_name", "games", ["white_name"])
    op.create_index("ix_games_black_name", "games", ["black_name"])
    op.create_index("ix_games_eco", "games", ["eco"])

    # ── analyses ─────────────────────────────────────────────────
    op.create_table(
        "analyses",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("game_id", sa.Integer(), nullable=False),
        sa.Column("engine_name", sa.String(length=50), nullable=False, server_default="stockfish"),
        sa.Column("engine_version", sa.String(length=50), nullable=True),
        sa.Column("nnue_id", sa.String(length=100), nullable=True),
        sa.Column("depth", sa.Integer(), nullable=False),
        sa.Column("multipv", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("threads", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("hash_mb", sa.Integer(), nullable=False, server_default="128"),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="queued"),
        sa.Column("progress", sa.Float(), nullable=False, server_default="0"),
        sa.Column("error_msg", sa.Text(), nullable=True),
        sa.Column("white_accuracy", sa.Float(), nullable=True),
        sa.Column("black_accuracy", sa.Float(), nullable=True),
        sa.Column("white_caps", sa.Float(), nullable=True),
        sa.Column("black_caps", sa.Float(), nullable=True),
        sa.Column("white_acpl", sa.Integer(), nullable=True),
        sa.Column("black_acpl", sa.Integer(), nullable=True),
        sa.Column("class_counts", sa.JSON(), nullable=True),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_analyses"),
        sa.ForeignKeyConstraint(
            ["game_id"], ["games.id"],
            name="fk_analyses_game_id_games", ondelete="CASCADE",
        ),
        sa.UniqueConstraint("game_id", name="uq_analyses_game_id"),
        sa.CheckConstraint("progress >= 0 AND progress <= 1", name="progress_range"),
    )
    op.create_index("ix_analyses_status", "analyses", ["status"])

    # ── moves ────────────────────────────────────────────────────
    op.create_table(
        "moves",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("game_id", sa.Integer(), nullable=False),
        sa.Column("analysis_id", sa.Integer(), nullable=True),
        sa.Column("ply", sa.Integer(), nullable=False),
        sa.Column("move_number", sa.Integer(), nullable=False),
        sa.Column("side", sa.String(length=5), nullable=False),
        sa.Column("san", sa.String(length=10), nullable=False),
        sa.Column("uci", sa.String(length=6), nullable=False),
        sa.Column("fen_before", sa.String(length=120), nullable=False),
        sa.Column("fen_after", sa.String(length=120), nullable=False),
        sa.Column("clock_ms", sa.Integer(), nullable=True),
        sa.Column("eval_cp", sa.Integer(), nullable=True),
        sa.Column("mate_in", sa.Integer(), nullable=True),
        sa.Column("best_move_uci", sa.String(length=6), nullable=True),
        sa.Column("best_line", sa.JSON(), nullable=True),
        sa.Column("played_eval_cp", sa.Integer(), nullable=True),
        sa.Column("cp_loss", sa.Integer(), nullable=True),
        sa.Column("win_prob_before", sa.Float(), nullable=True),
        sa.Column("win_prob_after", sa.Float(), nullable=True),
        sa.Column("classification", sa.String(length=20), nullable=True),
        sa.Column("is_book", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_moves"),
        sa.ForeignKeyConstraint(
            ["game_id"], ["games.id"],
            name="fk_moves_game_id_games", ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["analysis_id"], ["analyses.id"],
            name="fk_moves_analysis_id_analyses", ondelete="SET NULL",
        ),
        sa.UniqueConstraint("game_id", "ply", name="uq_moves_game_id_ply"),
        sa.CheckConstraint("side IN ('white', 'black')", name="side_valid"),
    )
    op.create_index("ix_moves_game_id_ply", "moves", ["game_id", "ply"])
    op.create_index("ix_moves_analysis_id", "moves", ["analysis_id"])
    op.create_index("ix_moves_classification", "moves", ["classification"])

    # ── engine_cache ─────────────────────────────────────────────
    op.create_table(
        "engine_cache",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("cache_key", sa.String(length=64), nullable=False),
        sa.Column("fen", sa.String(length=120), nullable=False),
        sa.Column("depth", sa.Integer(), nullable=False),
        sa.Column("multipv", sa.Integer(), nullable=False),
        sa.Column("engine_version", sa.String(length=50), nullable=False),
        sa.Column("eval_cp", sa.Integer(), nullable=True),
        sa.Column("mate_in", sa.Integer(), nullable=True),
        sa.Column("best_move_uci", sa.String(length=6), nullable=True),
        sa.Column("pv_json", sa.JSON(), nullable=True),
        sa.Column("nodes", sa.Integer(), nullable=True),
        sa.Column("time_ms", sa.Integer(), nullable=True),
        sa.Column("hit_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("last_used_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_engine_cache"),
        sa.UniqueConstraint("cache_key", name="uq_engine_cache_cache_key"),
    )
    op.create_index("ix_engine_cache_fen", "engine_cache", ["fen"])

    # ── generated_reports ────────────────────────────────────────
    op.create_table(
        "generated_reports",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("game_id", sa.Integer(), nullable=False),
        sa.Column("analysis_id", sa.Integer(), nullable=True),
        sa.Column("kind", sa.String(length=30), nullable=False, server_default="game_summary"),
        sa.Column("model", sa.String(length=80), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=True),
        sa.Column("content_md", sa.Text(), nullable=False),
        sa.Column("prompt_hash", sa.String(length=64), nullable=False),
        sa.Column("tokens", sa.Integer(), nullable=True),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column("meta_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_generated_reports"),
        sa.ForeignKeyConstraint(
            ["game_id"], ["games.id"],
            name="fk_generated_reports_game_id_games", ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["analysis_id"], ["analyses.id"],
            name="fk_generated_reports_analysis_id_analyses", ondelete="SET NULL",
        ),
        sa.UniqueConstraint(
            "game_id", "kind", "prompt_hash",
            name="uq_generated_reports_game_kind_prompt",
        ),
    )
    op.create_index(
        "ix_generated_reports_game_id_kind", "generated_reports", ["game_id", "kind"]
    )

    # ── generated_puzzles ────────────────────────────────────────
    op.create_table(
        "generated_puzzles",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("game_id", sa.Integer(), nullable=True),
        sa.Column("move_id", sa.Integer(), nullable=True),
        sa.Column("fen", sa.String(length=120), nullable=False),
        sa.Column("side_to_move", sa.String(length=5), nullable=False),
        sa.Column("solution_uci", sa.JSON(), nullable=False),
        sa.Column("themes", sa.JSON(), nullable=True),
        sa.Column("rating", sa.Integer(), nullable=True),
        sa.Column("source", sa.String(length=30), nullable=False, server_default="generated"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_generated_puzzles"),
        sa.ForeignKeyConstraint(
            ["game_id"], ["games.id"],
            name="fk_generated_puzzles_game_id_games", ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["move_id"], ["moves.id"],
            name="fk_generated_puzzles_move_id_moves", ondelete="SET NULL",
        ),
        sa.UniqueConstraint("game_id", "fen", name="uq_generated_puzzles_game_fen"),
    )
    op.create_index("ix_generated_puzzles_game_id", "generated_puzzles", ["game_id"])
    op.create_index("ix_generated_puzzles_rating", "generated_puzzles", ["rating"])

    # ── user_preferences ─────────────────────────────────────────
    op.create_table(
        "user_preferences",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("key", sa.String(length=80), nullable=False),
        sa.Column("value", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_user_preferences"),
        sa.UniqueConstraint("key", name="uq_user_preferences_key"),
    )


def downgrade() -> None:
    op.drop_table("user_preferences")
    op.drop_index("ix_generated_puzzles_rating", table_name="generated_puzzles")
    op.drop_index("ix_generated_puzzles_game_id", table_name="generated_puzzles")
    op.drop_table("generated_puzzles")
    op.drop_index("ix_generated_reports_game_id_kind", table_name="generated_reports")
    op.drop_table("generated_reports")
    op.drop_index("ix_engine_cache_fen", table_name="engine_cache")
    op.drop_table("engine_cache")
    op.drop_index("ix_moves_classification", table_name="moves")
    op.drop_index("ix_moves_analysis_id", table_name="moves")
    op.drop_index("ix_moves_game_id_ply", table_name="moves")
    op.drop_table("moves")
    op.drop_index("ix_analyses_status", table_name="analyses")
    op.drop_table("analyses")
    op.drop_index("ix_games_eco", table_name="games")
    op.drop_index("ix_games_black_name", table_name="games")
    op.drop_index("ix_games_white_name", table_name="games")
    op.drop_index("ix_games_imported_at", table_name="games")
    op.drop_table("games")
    op.drop_index("ix_openings_name", table_name="openings")
    op.drop_index("ix_openings_eco", table_name="openings")
    op.drop_table("openings")
