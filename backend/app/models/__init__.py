"""SQLAlchemy ORM models.

Importing this package imports every model module so that all tables are
registered on ``Base.metadata`` (required for Alembic autogenerate and for
``create_all`` in tests).
"""

from app.models.base import Base
from app.models.enums import (
    AnalysisStatus,
    Color,
    MoveClassification,
    PuzzleSource,
    ReportKind,
)
from app.models.opening import Opening
from app.models.game import Game
from app.models.analysis import Analysis
from app.models.move import Move
from app.models.engine_cache import EngineCache
from app.models.generated_report import GeneratedReport
from app.models.generated_puzzle import GeneratedPuzzle
from app.models.user_preference import UserPreference

__all__ = [
    "Base",
    # enums
    "AnalysisStatus",
    "Color",
    "MoveClassification",
    "PuzzleSource",
    "ReportKind",
    # models
    "Opening",
    "Game",
    "Analysis",
    "Move",
    "EngineCache",
    "GeneratedReport",
    "GeneratedPuzzle",
    "UserPreference",
]
