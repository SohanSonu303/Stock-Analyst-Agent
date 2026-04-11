"""
Node 1 — Quant Screener (Pure Python, no LLM)
Fetches OHLCV for the universe, runs all 5 strategies, shortlists tickers.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import date

from src.state import AgentState
from src.strategies import STRATEGIES
from src.tools.data import fetch_ohlcv, fetch_index
from src.tools.events import emit

logger = logging.getLogger(__name__)

_CONCURRENCY = 10  # max parallel yfinance requests
_MAX_SHORTLIST = 15


async def _scan_ticker(
    ticker: str,
    index_df,
    semaphore: asyncio.Semaphore,
) -> tuple[str, dict | None]:
    async with semaphore:
        try:
            df = await asyncio.to_thread(fetch_ohlcv, ticker)
            if df.empty or len(df) < 22:
                return ticker, None
            for strategy_fn in STRATEGIES:
                result = strategy_fn(df, index_df)
                if result is not None:
                    return ticker, result
        except Exception as exc:
            logger.warning("Screener error for %s: %s", ticker, exc)
    return ticker, None


async def screener_node(state: AgentState) -> dict:
    await emit(state, {"type": "node_start", "node": "screener"})

    # Fetch Nifty 50 index for RS strategy and market trend
    try:
        index_df = await asyncio.to_thread(fetch_index, "^NSEI")
    except Exception as exc:
        logger.error("Failed to fetch Nifty index: %s", exc)
        index_df = None

    market_trend = "neutral"
    nifty_pct_change = 0.0
    if index_df is not None and not index_df.empty and len(index_df) >= 2:
        nifty_pct_change = float(
            (index_df["close"].iloc[-1] / index_df["close"].iloc[-2] - 1) * 100
        )
        if nifty_pct_change > 0.3:
            market_trend = "bullish"
        elif nifty_pct_change < -0.3:
            market_trend = "bearish"

    semaphore = asyncio.Semaphore(_CONCURRENCY)
    tasks = [
        _scan_ticker(ticker, index_df if index_df is not None else __import__("pandas").DataFrame(), semaphore)
        for ticker in state["universe"]
    ]
    results = await asyncio.gather(*tasks)

    shortlisted: list[str] = []
    strategy_hits: dict[str, dict] = {}
    errors: list[str] = list(state.get("errors", []))

    for ticker, hit in results:
        if hit is not None:
            shortlisted.append(ticker)
            strategy_hits[ticker] = hit
            if len(shortlisted) >= _MAX_SHORTLIST:
                break

    await emit(state, {
        "type": "screener_result",
        "shortlisted": shortlisted,
        "market_trend": market_trend,
        "nifty_pct_change": round(nifty_pct_change, 2),
        "total_scanned": len(state["universe"]),
    })

    return {
        "run_date": date.today().isoformat(),
        "market_trend": market_trend,
        "nifty_pct_change": round(nifty_pct_change, 2),
        "shortlisted": shortlisted,
        "strategy_hits": strategy_hits,
        "analyses": {},
        "errors": errors,
    }
