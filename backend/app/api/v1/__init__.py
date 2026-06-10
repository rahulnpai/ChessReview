"""API v1 router aggregator.

Mounts every resource router under a single ``APIRouter`` that ``main.py``
includes with the configured prefix. Engine-dependent routers are wired here
as scaffolding; their handlers return 503 until the engine/LLM services land.
"""

from fastapi import APIRouter

from app.api.v1 import analysis, coach, engine, games, play, review, system

api_router = APIRouter()
api_router.include_router(system.router, prefix="/system", tags=["system"])
api_router.include_router(games.router, prefix="/games", tags=["games"])
api_router.include_router(review.router, prefix="/games", tags=["review"])
api_router.include_router(analysis.router, tags=["analysis"])
api_router.include_router(engine.router, prefix="/engine", tags=["engine"])
api_router.include_router(coach.router, prefix="/coach", tags=["coach"])
api_router.include_router(play.router, prefix="/play", tags=["play"])

__all__ = ["api_router"]
