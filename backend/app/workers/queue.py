"""In-process async analysis job queue.

A bounded set of worker tasks pull analysis ids off an ``asyncio.Queue`` and
run them through the :class:`AnalysisRunner`. This is deliberately in-memory
and single-process — it suits the server/desktop deployment. The seam is small
(``submit`` / handler), so it can be swapped for Redis/RQ if horizontal scaling
is ever needed without touching the API or runner.

On startup, ``requeue_pending`` re-enqueues analyses left ``queued``/``running``
by a previous process, giving crash-resumability (the runner re-evaluates from
the start; cached positions make the re-run cheap).
"""

from __future__ import annotations

import asyncio

from app.config import Settings, get_settings
from app.core.logging import get_logger
from app.services.analysis import list_pending_analysis_ids
from app.services.analysis.runner import AnalysisRunner

logger = get_logger(__name__)


class AnalysisQueue:
    def __init__(self, runner: AnalysisRunner, settings: Settings | None = None) -> None:
        self._runner = runner
        self._settings = settings or get_settings()
        self._queue: asyncio.Queue[int] = asyncio.Queue()
        self._workers: list[asyncio.Task] = []
        self._running = False

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def depth(self) -> int:
        """Number of jobs currently waiting (not counting in-flight)."""
        return self._queue.qsize()

    async def submit(self, analysis_id: int) -> None:
        """Enqueue an analysis id for background processing."""
        await self._queue.put(analysis_id)
        logger.info("queued analysis %d (backlog=%d)", analysis_id, self._queue.qsize())

    async def start(self, requeue_pending: bool = True) -> None:
        if self._running:
            return
        self._running = True
        n = max(1, self._settings.analysis_workers)
        self._workers = [
            asyncio.create_task(self._worker(i), name=f"analysis-worker-{i}")
            for i in range(n)
        ]
        logger.info("analysis queue started with %d worker(s)", n)

        if requeue_pending:
            pending = await asyncio.to_thread(list_pending_analysis_ids)
            for aid in pending:
                await self.submit(aid)
            if pending:
                logger.info("requeued %d pending analysis job(s)", len(pending))

    async def stop(self) -> None:
        if not self._running:
            return
        self._running = False
        for task in self._workers:
            task.cancel()
        await asyncio.gather(*self._workers, return_exceptions=True)
        self._workers = []
        logger.info("analysis queue stopped")

    async def _worker(self, idx: int) -> None:
        while True:
            analysis_id = await self._queue.get()
            try:
                await self._runner.run(analysis_id)
            except asyncio.CancelledError:
                raise
            except Exception:  # noqa: BLE001 - keep the worker alive
                logger.exception("worker %d: unhandled error on analysis %d", idx, analysis_id)
            finally:
                self._queue.task_done()
