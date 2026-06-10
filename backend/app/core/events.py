"""In-process pub/sub event bus.

Bridges background workers (producers) to SSE endpoints (consumers) without
coupling them. Each topic (e.g. ``"analysis:42"``) fans out to any number of
async subscriber queues. This is deliberately in-memory: it suits the
single-process server / desktop deployment. The interface is small enough to
swap for Redis pub/sub if the deployment ever scales horizontally.
"""

from __future__ import annotations

import asyncio
from collections import defaultdict
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from app.core.logging import get_logger

logger = get_logger(__name__)


class EventBus:
    def __init__(self, max_queue: int = 1000) -> None:
        self._subscribers: dict[str, set[asyncio.Queue]] = defaultdict(set)
        self._max_queue = max_queue
        self._lock = asyncio.Lock()

    async def publish(self, topic: str, event: dict[str, Any]) -> None:
        """Deliver ``event`` to all current subscribers of ``topic``."""
        async with self._lock:
            queues = list(self._subscribers.get(topic, ()))
        for q in queues:
            try:
                q.put_nowait(event)
            except asyncio.QueueFull:
                # Slow consumer: drop the event rather than stall the producer.
                logger.warning("dropping event for slow subscriber on %s", topic)

    @asynccontextmanager
    async def subscribe(self, topic: str) -> AsyncIterator[asyncio.Queue]:
        """Async context manager yielding a queue of events for ``topic``."""
        queue: asyncio.Queue = asyncio.Queue(maxsize=self._max_queue)
        async with self._lock:
            self._subscribers[topic].add(queue)
        try:
            yield queue
        finally:
            async with self._lock:
                self._subscribers[topic].discard(queue)
                if not self._subscribers[topic]:
                    self._subscribers.pop(topic, None)


# Singleton bus shared across the process.
event_bus = EventBus()
