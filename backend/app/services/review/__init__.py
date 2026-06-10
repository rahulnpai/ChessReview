"""Post-analysis review: puzzle generation and human-readable reports.

Both are deterministic and offline (engine is the source of truth). The report
text is templated rather than LLM-authored so it works without Ollama; the LLM
coach can later enrich these via the ``generated_reports`` table.
"""

from app.services.review.puzzles import generate_puzzles_for_analysis
from app.services.review.reports import generate_reports_for_analysis


def generate_review(analysis_id: int) -> dict:
    """Generate puzzles + all review reports for a completed analysis."""
    puzzle_ids = generate_puzzles_for_analysis(analysis_id)
    report_ids = generate_reports_for_analysis(analysis_id)
    return {"puzzle_ids": puzzle_ids, "report_ids": report_ids}


__all__ = [
    "generate_review",
    "generate_puzzles_for_analysis",
    "generate_reports_for_analysis",
]
