"""
Per-run event bus for SSE streaming.
Nodes call `await emit(state, event)` to publish progress.
In CLI mode, the queue is None and events are silently dropped.
"""
from __future__ import annotations

import asyncio
from typing import Any


async def emit(state: dict, event: dict) -> None:
    """Push an event onto the run's asyncio.Queue (no-op in CLI mode)."""
    queue: asyncio.Queue | None = state.get("event_queue")
    if queue is not None:
        await queue.put(event)


def make_queue() -> asyncio.Queue:
    """Create a fresh event queue for a new scan run."""
    return asyncio.Queue()
