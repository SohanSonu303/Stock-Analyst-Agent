"""
44 SMA / 50 EMA Pullback Strategy
Trigger: Stock in uptrend (>200 SMA), pulls back to touch 50 EMA today, closes green.
Psychology: Institutions buy at the 50 EMA "fair value" during uptrends.
"""
from __future__ import annotations

import pandas as pd

from src.tools.indicators import ema, sma, rsi, atr


def scan(df: pd.DataFrame, index_df: pd.DataFrame) -> dict | None:
    if len(df) < 201:
        return None

    close_today = float(df["close"].iloc[-1])
    open_today = float(df["open"].iloc[-1])
    high_today = float(df["high"].iloc[-1])
    low_today = float(df["low"].iloc[-1])

    ema_50 = ema(df, length=50)
    sma_200 = sma(df, length=200)
    rsi_14 = rsi(df, length=14)
    atr_14 = atr(df, length=14)

    if any(v != v for v in [ema_50, sma_200, rsi_14, atr_14]):
        return None

    uptrend = close_today > sma_200
    touched_ema = low_today <= ema_50 <= high_today
    green_candle = close_today > open_today
    # Not overbought (RSI under 70 prevents buying extended pullbacks)
    not_overbought = rsi_14 < 70

    if not (uptrend and touched_ema and green_candle and not_overbought):
        return None

    sl = low_today - 0.5 * atr_14
    target = close_today + 2.0 * (close_today - sl)

    return {
        "strategy": "ema_pullback",
        "entry_hint": round(close_today, 2),
        "sl_hint": round(sl, 2),
        "target_hint": round(target, 2),
        "raw_features": {
            "close": close_today,
            "low": low_today,
            "ema_50": round(ema_50, 2),
            "sma_200": round(sma_200, 2),
            "rsi_14": round(rsi_14, 2),
            "atr_14": round(atr_14, 2),
            "above_sma_200": uptrend,
            "touched_ema_50": touched_ema,
            "green_candle": green_candle,
        },
    }
