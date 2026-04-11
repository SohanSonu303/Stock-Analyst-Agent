"""
Node 4 — Confidence / Probability Scorer
Deterministic Python scoring based on confluence factors.
LLM only writes the human-readable reasoning narrative.
Drops tickers with confidence < 60.
"""
from __future__ import annotations

import json
import logging

from src.state import AgentState
from src.tools.llm import chat_json
from src.tools.events import emit

logger = logging.getLogger(__name__)

_SYSTEM = """You are a senior portfolio manager at an Indian hedge fund.
You receive a confluence scorecard for a swing-trade setup and must write one short paragraph
explaining WHY the setup has the given confidence score.

Cite the specific factors: market trend, news sentiment, volume strength, setup quality.
Be direct and specific. No generic advice. No disclaimers.
Respond ONLY with valid JSON:
{"reasoning": "<one paragraph, 2-4 sentences>"}
"""


def _compute_score(analysis: dict, market_trend: str, nifty_pct_change: float) -> tuple[int, list[str]]:
    """Return (score, list of contributing factors)."""
    score = 50
    factors: list[str] = ["Base probability: 50%"]

    if market_trend == "bullish":
        score += 10
        factors.append(f"+10 Nifty bullish ({nifty_pct_change:+.2f}%)")
    elif market_trend == "bearish":
        score -= 5
        factors.append(f"-5 Nifty bearish ({nifty_pct_change:+.2f}%)")

    # Sector trend placeholder — Phase 2: wire sector ETF comparisons
    # For now, neutral sector = no adjustment (comment documents the extension point)
    factors.append("+0 Sector trend: neutral (Phase-2 extension)")

    sentiment = analysis.get("news_sentiment", "neutral")
    if sentiment == "bullish":
        score += 5
        factors.append("+5 News sentiment: bullish")
    elif sentiment == "bearish":
        score -= 5
        factors.append("-5 News sentiment: bearish")

    raw = analysis.get("raw_features", {})
    vol_ratio = raw.get("vol_ratio", 0) or 0
    if vol_ratio >= 3.0:
        score += 5
        factors.append(f"+5 Volume {vol_ratio:.1f}x average (≥3x threshold)")

    if analysis.get("setup_quality") == "A":
        score += 5
        factors.append("+5 Setup quality: A-grade")

    score = min(95, max(0, score))
    return score, factors


async def probability_node(state: AgentState) -> dict:
    await emit(state, {"type": "node_start", "node": "probability"})

    analyses = dict(state.get("analyses", {}))
    surviving: list[str] = []
    errors: list[str] = list(state.get("errors", []))

    for ticker in state["shortlisted"]:
        analysis = analyses.get(ticker, {})

        # Skip vetoed tickers (confidence already set to 0)
        if analysis.get("confidence") == 0:
            continue

        await emit(state, {"type": "ticker_progress", "ticker": ticker, "phase": "probability"})

        score, factors = _compute_score(
            analysis,
            state.get("market_trend", "neutral"),
            state.get("nifty_pct_change", 0.0),
        )

        if score < 60:
            logger.info("%s dropped: confidence %d < 60", ticker, score)
            continue

        # LLM only for the reasoning narrative
        scorecard = {
            "ticker": ticker,
            "strategy": analysis.get("strategy"),
            "setup_quality": analysis.get("setup_quality"),
            "confidence_score": score,
            "factors": factors,
            "market_trend": state.get("market_trend"),
            "news_sentiment": analysis.get("news_sentiment"),
            "rr_ratio": analysis.get("rr_ratio"),
            "entry": analysis.get("entry"),
            "stop_loss": analysis.get("stop_loss"),
            "target": analysis.get("target"),
        }

        try:
            llm_result = await chat_json(
                system=_SYSTEM,
                user=f"Scorecard:\n{json.dumps(scorecard, indent=2)}",
            )
            final_reasoning = str(llm_result.get("reasoning", ""))
        except Exception as exc:
            logger.warning("Probability LLM failed for %s: %s", ticker, exc)
            final_reasoning = f"Confidence {score}% based on: {'; '.join(factors)}"

        # Combine analyst reasoning with probability reasoning
        prior_reasoning = analysis.get("reasoning", "")
        analyses[ticker]["confidence"] = score
        analyses[ticker]["reasoning"] = f"{prior_reasoning} {final_reasoning}".strip()

        surviving.append(ticker)
        await emit(state, {
            "type": "ticker_done",
            "ticker": ticker,
            "confidence": score,
            "analysis": {k: v for k, v in analyses[ticker].items() if k != "raw_features"},
        })

    return {
        "shortlisted": surviving,
        "analyses": analyses,
        "errors": errors,
    }
