"""
Node 5 — Report Generator
Renders the final markdown report and writes it to reports/{YYYY-MM-DD}.md.
Emits the done SSE event with the full markdown.
"""
from __future__ import annotations

import logging
import math
from pathlib import Path

from src.state import AgentState
from src.tools.events import emit

logger = logging.getLogger(__name__)

REPORTS_DIR = Path("reports")

# Expected timeframe bounds (min_days, max_days) per strategy
_STRATEGY_BOUNDS: dict[str, tuple[int, int]] = {
    "breakout_retest":  (2, 5),
    "ema_pullback":     (3, 8),
    "relative_strength": (4, 10),
    "volume_climax":    (5, 12),
    "fib_pullback":     (3, 7),
}

# Fraction of ATR the stock is assumed to cover per day toward target
_ATR_DAILY_PROGRESS = 0.5


def _estimate_timeframe(analysis: dict) -> str:
    """Estimate trading days to reach target.

    Uses ATR-based calculation when available (4 of 5 strategies expose atr_14
    in raw_features). Falls back to strategy-specific bounds when ATR is missing.
    """
    strategy = analysis.get("strategy", "")
    entry = analysis.get("entry", 0.0)
    target = analysis.get("target", 0.0)
    atr_14 = float(analysis.get("raw_features", {}).get("atr_14", 0))

    lo, hi = _STRATEGY_BOUNDS.get(strategy, (3, 10))

    if atr_14 > 0 and entry > 0 and target > entry:
        target_dist = target - entry
        # Conservative: stock covers 50 % of ATR per day toward target
        est = math.ceil(target_dist / (atr_14 * _ATR_DAILY_PROGRESS))
        # Clamp within [lo, hi + 2] to stay realistic but not over-clip
        est = max(lo, min(hi + 2, est))
        return f"~{est} trading days"

    return f"{lo}–{hi} trading days"


def _render_ticker_block(analysis: dict) -> str:
    ticker = analysis.get("ticker", "UNKNOWN")
    strategy_name = analysis.get("strategy", "").replace("_", " ").title()
    quality = analysis.get("setup_quality", "?")
    confidence = analysis.get("confidence", 0)
    entry = analysis.get("entry", 0)
    sl = analysis.get("stop_loss", 0)
    target = analysis.get("target", 0)
    rr = analysis.get("rr_ratio", 0)
    sentiment = analysis.get("news_sentiment", "neutral").capitalize()
    risk_flag = analysis.get("risk_flag")
    news_summary = analysis.get("news_summary", "")
    reasoning = analysis.get("reasoning", "")
    timeframe = _estimate_timeframe(analysis)

    bar = "█" * (confidence // 10) + "░" * (10 - confidence // 10)
    risk_line = f"\n> ⚠️ **Risk flag:** {risk_flag}" if risk_flag else ""

    return f"""---

### {ticker}
**Strategy:** {strategy_name} &nbsp;|&nbsp; **Setup Grade:** {quality} &nbsp;|&nbsp; **Confidence:** {confidence}%
`{bar}` {confidence}%
{risk_line}

**Setup:** {reasoning}

**Catalyst / News:** {sentiment} — {news_summary}

| | Price (₹) |
|---|---|
| **Entry** | {entry:,.2f} |
| **Stop Loss** | {sl:,.2f} |
| **Target** | {target:,.2f} |
| **Risk:Reward** | 1 : {rr:.1f} |
| **Expected Timeframe** | {timeframe} |

"""


def _render_report(state: AgentState) -> str:
    run_date = state.get("run_date", "Unknown")
    market_trend = state.get("market_trend", "neutral").capitalize()
    nifty_pct = state.get("nifty_pct_change", 0.0)
    analyses = state.get("analyses", {})
    surviving = state.get("shortlisted", [])

    header = f"""# Stock Analyst Agent — Daily Report
**Date:** {run_date} &nbsp;|&nbsp; **Market Context:** Nifty 50 is **{market_trend}** ({nifty_pct:+.2f}%)

"""

    if not surviving:
        return header + (
            "> **No valid setups found today.** Cash is a position. "
            "Wait for high-probability entries — the market will provide them.\n"
        )

    setup_count = len(surviving)
    body = f"**{setup_count} setup{'s' if setup_count != 1 else ''} identified** after screening, technical analysis, news vetting, and confidence scoring.\n"

    for ticker in surviving:
        analysis = analyses.get(ticker)
        if analysis:
            body += _render_ticker_block(analysis)

    errors = state.get("errors", [])
    if errors:
        body += "\n---\n### Errors / Warnings\n"
        for e in errors:
            body += f"- {e}\n"

    return header + body


async def reporter_node(state: AgentState) -> dict:
    await emit(state, {"type": "node_start", "node": "reporter"})

    report_md = _render_report(state)

    # Write to disk
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    run_date = state.get("run_date", "unknown")
    report_path = REPORTS_DIR / f"{run_date}.md"
    report_path.write_text(report_md, encoding="utf-8")

    await emit(state, {
        "type": "done",
        "report_markdown": report_md,
        "report_path": str(report_path),
    })

    return {"final_report": report_md}
