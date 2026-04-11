"""
LangGraph shared state schema.
All nodes read from and write to AgentState.
event_queue is None in CLI mode; asyncio.Queue in server mode.
"""
from __future__ import annotations

from typing import Any
from typing_extensions import TypedDict


class StockAnalysis(TypedDict, total=False):
    ticker: str
    strategy: str               # which scan triggered (e.g. "breakout_retest")
    raw_features: dict          # scalar features from the strategy scan
    setup_quality: str          # LLM grade: "A", "B", or "C"
    entry: float
    stop_loss: float
    target: float
    rr_ratio: float             # (target - entry) / (entry - stop_loss), computed in Python
    news_sentiment: str         # "bullish" | "neutral" | "bearish"
    risk_flag: str | None       # e.g. "SEBI investigation" — vetoes the trade
    news_summary: str
    confidence: int             # 0–100 deterministic confluence score
    reasoning: str              # LLM one-para narrative


class AgentState(TypedDict):
    run_date: str
    universe: list[str]         # list of ticker symbols to scan
    market_trend: str           # "bullish" | "bearish" | "neutral"
    nifty_pct_change: float
    shortlisted: list[str]      # tickers that passed strategy scans
    strategy_hits: dict[str, dict]  # ticker → raw strategy scan result
    analyses: dict[str, StockAnalysis]
    final_report: str
    errors: list[str]
    event_queue: Any            # asyncio.Queue or None
