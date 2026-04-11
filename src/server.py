"""
FastAPI web server.
Serves the static HTML/CSS/JS frontend and exposes the scan API with SSE streaming.

Run: uvicorn src.server:app --reload --port 8000
"""
from __future__ import annotations

import asyncio
import json
import logging
import uuid
from datetime import date
from pathlib import Path
from typing import AsyncGenerator

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from src.universe.loader import load_universe
from src.tools.events import make_queue

logger = logging.getLogger(__name__)

app = FastAPI(title="Stock Analyst Agent", version="0.1.0")

# Serve static files (CSS, JS)
WEB_DIR = Path(__file__).parent.parent / "web"
if WEB_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")

REPORTS_DIR = Path("reports")

# In-memory store of active runs: run_id → asyncio.Queue
_active_runs: dict[str, asyncio.Queue] = {}


class ScanRequest(BaseModel):
    universe: str = "nifty50"   # "nifty50" | "nifty500"
    ticker: str | None = None    # single ticker override


@app.get("/", response_class=HTMLResponse)
async def index():
    """Serve the single-page frontend."""
    html_path = WEB_DIR / "index.html"
    if not html_path.exists():
        return HTMLResponse("<h1>Frontend not found</h1>", status_code=404)
    return HTMLResponse(html_path.read_text(encoding="utf-8"))


@app.post("/api/scan")
async def start_scan(req: ScanRequest) -> dict:
    """
    Kick off a new scan run asynchronously.
    Returns a run_id; connect to /api/scan/{run_id}/events for SSE progress.
    """
    run_id = str(uuid.uuid4())
    queue = make_queue()
    _active_runs[run_id] = queue

    # Build universe
    if req.ticker:
        universe = [req.ticker]
    else:
        try:
            universe = load_universe(req.universe)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    # Launch scan in background — do not await here
    asyncio.create_task(_run_scan(run_id, universe, queue))

    return {"run_id": run_id, "universe_size": len(universe)}


async def _run_scan(run_id: str, universe: list[str], queue: asyncio.Queue) -> None:
    """Run the full LangGraph pipeline and push events to the queue."""
    from src.graph import compiled_graph

    initial_state = {
        "run_date": date.today().isoformat(),
        "universe": universe,
        "market_trend": "neutral",
        "nifty_pct_change": 0.0,
        "shortlisted": [],
        "strategy_hits": {},
        "analyses": {},
        "final_report": "",
        "errors": [],
        "event_queue": queue,
    }

    try:
        await compiled_graph.ainvoke(initial_state)
    except Exception as exc:
        logger.exception("Scan %s failed: %s", run_id, exc)
        await queue.put({"type": "error", "message": str(exc)})
    finally:
        # Sentinel so the SSE generator knows the run is over
        await queue.put({"type": "_sentinel"})
        _active_runs.pop(run_id, None)


@app.get("/api/scan/{run_id}/events")
async def scan_events(run_id: str):
    """SSE stream for a running scan. Closes automatically when scan finishes."""
    queue = _active_runs.get(run_id)
    if queue is None:
        raise HTTPException(status_code=404, detail="Run not found or already completed")

    async def event_generator() -> AsyncGenerator[dict, None]:
        while True:
            try:
                event = await asyncio.wait_for(queue.get(), timeout=120.0)
            except asyncio.TimeoutError:
                # Keep-alive ping
                yield {"event": "ping", "data": "{}"}
                continue

            if event.get("type") == "_sentinel":
                break

            yield {"event": event["type"], "data": json.dumps(event)}

            if event.get("type") in ("done", "error"):
                break

    return EventSourceResponse(event_generator())


@app.get("/api/reports")
async def list_reports() -> list[dict]:
    """List saved report files sorted by date descending."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    files = sorted(REPORTS_DIR.glob("*.md"), reverse=True)
    return [{"date": f.stem, "filename": f.name} for f in files]


@app.get("/api/reports/{report_date}")
async def get_report(report_date: str) -> dict:
    """Return the markdown content of a saved report."""
    # Sanitise input — only allow date-like filenames
    safe = report_date.replace("..", "").replace("/", "")
    path = REPORTS_DIR / f"{safe}.md"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Report not found")
    return {"date": safe, "markdown": path.read_text(encoding="utf-8")}
