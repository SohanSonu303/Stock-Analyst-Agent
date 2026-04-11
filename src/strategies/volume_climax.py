"""
VSA / Volume Climax Strategy
Trigger: Highest volume in 120 days, small candle body, price at or near 6-month low.
Psychology: Retail panic-selling absorbed by institutions = smart money accumulation.
"""
from __future__ import annotations

import pandas as pd

from src.tools.indicators import atr, volume_avg


def scan(df: pd.DataFrame, index_df: pd.DataFrame) -> dict | None:
    if len(df) < 121:
        return None

    close_today = float(df["close"].iloc[-1])
    open_today = float(df["open"].iloc[-1])
    high_today = float(df["high"].iloc[-1])
    low_today = float(df["low"].iloc[-1])
    vol_today = float(df["volume"].iloc[-1])

    # Highest volume in last 120 bars (including today)
    max_vol_120 = float(df["volume"].iloc[-120:].max())
    # 6-month low (approx 126 trading days)
    low_6m = float(df["low"].iloc[-126:].min())
    # Candle metrics
    candle_range = high_today - low_today
    candle_body = abs(close_today - open_today)
    small_body = (candle_body / candle_range) < 0.35 if candle_range > 0 else False

    atr_14 = atr(df, length=14)
    if atr_14 != atr_14:
        return None

    at_6m_low = low_today <= low_6m * 1.03      # within 3% of 6m low
    vol_climax = vol_today >= max_vol_120 * 0.95  # today's vol ≥ 95% of max (today IS the max)
    # Verify today is actually the max
    is_max_vol = vol_today == max_vol_120

    if not (is_max_vol and small_body and at_6m_low):
        return None

    # Entry above today's high (breakout of climax candle)
    entry = high_today + 0.1 * atr_14
    sl = low_today - 0.2 * atr_14
    target = entry + 2.5 * (entry - sl)

    return {
        "strategy": "volume_climax",
        "entry_hint": round(entry, 2),
        "sl_hint": round(sl, 2),
        "target_hint": round(target, 2),
        "raw_features": {
            "close": close_today,
            "low_today": low_today,
            "low_6m": round(low_6m, 2),
            "vol_today": vol_today,
            "max_vol_120d": max_vol_120,
            "body_to_range_ratio": round(candle_body / candle_range if candle_range else 0, 3),
            "atr_14": round(atr_14, 2),
            "at_6m_low": at_6m_low,
            "small_body": small_body,
        },
    }
