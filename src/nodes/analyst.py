"""
Node 2 — Technical Analyst (LLM)
For each shortlisted ticker, sends pre-computed features to the LLM to:
- Grade setup quality (A/B/C)
- Confirm or tighten entry/SL/target
Computes R:R ratio in Python. Drops C-grade or rr_ratio < 2.
"""
from __future__ import annotations

import json
import logging

from src.state import AgentState, StockAnalysis
from src.tools.data import fetch_ohlcv
from src.tools.indicators import ema, sma, rsi, atr, volume_avg
from src.tools.llm import chat_json
from src.tools.events import emit

logger = logging.getLogger(__name__)

_SYSTEM = """You are a professional technical analyst specialising in Indian equities (NSE/BSE).
You receive pre-computed technical features for a stock and must evaluate the trade setup.
Respond ONLY with valid JSON matching this exact schema:
{
  "setup_quality": "A" | "B" | "C",
  "entry": <float>,
  "stop_loss": <float>,
  "target": <float>,
  "reasoning": "<1-2 sentence technical justification>"
}
Rules:
- A = high-conviction setup, clear structure, strong signals
- B = decent setup with one or two caveats
- C = weak or potentially a fakeout — not worth trading
- Entry must be >= stop_loss, target must be > entry
- Do not compute indicators yourself — trust the provided figures
"""


def _build_features(ticker: str, hit: dict) -> dict:
    """Fetch OHLCV and compute a compact feature dict for the LLM prompt."""
    try:
        df = fetch_ohlcv(ticker)
    except Exception:
        return {}

    if df.empty or len(df) < 22:
        return {}

    last_10_close = [round(float(x), 2) for x in df["close"].iloc[-10:].tolist()]
    last_10_vol = [int(x) for x in df["volume"].iloc[-10:].tolist()]

    return {
        "ticker": ticker,
        "strategy": hit["strategy"],
        "entry_hint": hit["entry_hint"],
        "sl_hint": hit["sl_hint"],
        "target_hint": hit["target_hint"],
        "last_10_closes": last_10_close,
        "last_10_volumes": last_10_vol,
        "ema_50": round(ema(df, 50), 2),
        "sma_200": round(sma(df, 200), 2) if len(df) >= 200 else None,
        "rsi_14": round(rsi(df, 14), 2),
        "atr_14": round(atr(df, 14), 2),
        "vol_20d_avg": round(volume_avg(df, 20), 0),
        "raw_features": hit.get("raw_features", {}),
    }


async def analyst_node(state: AgentState) -> dict:
    await emit(state, {"type": "node_start", "node": "analyst"})

    analyses: dict[str, StockAnalysis] = dict(state.get("analyses", {}))
    surviving: list[str] = []
    errors: list[str] = list(state.get("errors", []))

    for ticker in state["shortlisted"]:
        await emit(state, {"type": "ticker_progress", "ticker": ticker, "phase": "analyst"})

        hit = state["strategy_hits"].get(ticker, {})
        features = _build_features(ticker, hit)

        if not features:
            errors.append(f"{ticker}: failed to build feature dict")
            continue

        try:
            result = await chat_json(
                system=_SYSTEM,
                user=f"Evaluate this setup:\n{json.dumps(features, indent=2)}",
            )
        except Exception as exc:
            logger.error("Analyst LLM failed for %s: %s", ticker, exc)
            errors.append(f"{ticker}: analyst LLM error — {exc}")
            continue

        setup_quality = str(result.get("setup_quality", "C")).upper()
        entry = float(result.get("entry", features["entry_hint"]))
        stop_loss = float(result.get("stop_loss", features["sl_hint"]))
        target = float(result.get("target", features["target_hint"]))

        # R:R computed in Python — never trust the LLM for this
        risk = entry - stop_loss
        if risk <= 0:
            logger.warning("%s: invalid entry/SL (risk <= 0), dropping", ticker)
            continue
        rr_ratio = round((target - entry) / risk, 2)

        if setup_quality == "C" or rr_ratio < 2.0:
            logger.info("%s dropped: quality=%s rr=%.2f", ticker, setup_quality, rr_ratio)
            continue

        analyses[ticker] = StockAnalysis(
            ticker=ticker,
            strategy=hit.get("strategy", ""),
            raw_features=hit.get("raw_features", {}),
            setup_quality=setup_quality,
            entry=round(entry, 2),
            stop_loss=round(stop_loss, 2),
            target=round(target, 2),
            rr_ratio=rr_ratio,
            reasoning=str(result.get("reasoning", "")),
        )
        surviving.append(ticker)

    return {
        "shortlisted": surviving,
        "analyses": analyses,
        "errors": errors,
    }
