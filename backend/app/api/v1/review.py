"""Review endpoints: generated puzzles and review reports for a game."""

from __future__ import annotations

from fastapi import APIRouter
from sqlalchemy import select

from app.core.deps import DBSession
from app.core.errors import ConflictError, NotFoundError
from app.models.analysis import Analysis
from app.models.enums import AnalysisStatus
from app.models.game import Game
from app.models.generated_puzzle import GeneratedPuzzle
from app.models.generated_report import GeneratedReport
from app.schemas.review import GenerateReviewResponse, PuzzleOut, ReportOut
from app.services.review import generate_review

router = APIRouter()


def _require_completed_analysis(db, game_id: int) -> Analysis:
    game = db.get(Game, game_id)
    if game is None:
        raise NotFoundError(f"game {game_id} not found")
    analysis = db.scalar(select(Analysis).where(Analysis.game_id == game_id))
    if analysis is None or analysis.status != AnalysisStatus.done.value:
        raise ConflictError("game has no completed analysis to review")
    return analysis


@router.post(
    "/{game_id}/review",
    response_model=GenerateReviewResponse,
    summary="Generate puzzles + review reports for a game",
)
def generate(game_id: int, db: DBSession) -> GenerateReviewResponse:
    analysis = _require_completed_analysis(db, game_id)
    result = generate_review(analysis.id)  # opens its own sessions
    return GenerateReviewResponse(
        puzzles=len(result["puzzle_ids"]),
        reports=len(result["report_ids"]),
        puzzle_ids=result["puzzle_ids"],
        report_ids=result["report_ids"],
    )


@router.get("/{game_id}/puzzles", response_model=list[PuzzleOut], summary="List puzzles")
def list_puzzles(game_id: int, db: DBSession) -> list[PuzzleOut]:
    if db.get(Game, game_id) is None:
        raise NotFoundError(f"game {game_id} not found")
    rows = db.scalars(
        select(GeneratedPuzzle)
        .where(GeneratedPuzzle.game_id == game_id)
        .order_by(GeneratedPuzzle.id)
    ).all()
    return [PuzzleOut.model_validate(r) for r in rows]


@router.get("/{game_id}/reports", response_model=list[ReportOut], summary="List reports")
def list_reports(game_id: int, db: DBSession) -> list[ReportOut]:
    if db.get(Game, game_id) is None:
        raise NotFoundError(f"game {game_id} not found")
    rows = db.scalars(
        select(GeneratedReport)
        .where(GeneratedReport.game_id == game_id)
        .order_by(GeneratedReport.id)
    ).all()
    return [ReportOut.model_validate(r) for r in rows]


@router.get(
    "/{game_id}/reports/{kind}",
    response_model=ReportOut,
    summary="Get one report by kind",
)
def get_report(game_id: int, kind: str, db: DBSession) -> ReportOut:
    report = db.scalar(
        select(GeneratedReport).where(
            GeneratedReport.game_id == game_id, GeneratedReport.kind == kind
        )
    )
    if report is None:
        raise NotFoundError(f"report '{kind}' not found for game {game_id}")
    return ReportOut.model_validate(report)
