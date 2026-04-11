"""
Breakout & Retest Strategy
Trigger: Daily close breaks above the 20-day high with 2x+ volume, and price is above the 50 EMA.
Psychology: High-volume breakout = institutional hands pushing out of accumulation.
"""
from __future__ import annotations

import pandas as pd

from src.tools.indicators import ema, volume_avg


def scan(df: pd.DataFrame, index_df: pd.DataFrame) -> dict | None:
    if len(df) < 22:
        return None

    close_today = float(df["close"].iloc[-1])
    open_today = float(df["open"].iloc[-1])
    high_today = float(df["high"].iloc[-1])
    low_today = float(df["low"].iloc[-1])
    vol_today = float(df["volume"].iloc[-1])

    # 20-day high (excluding today)
    high_20d = float(df["high"].iloc[-21:-1].max())
    vol_20d_avg = volume_avg(df.iloc[:-1], length=20)
    ema_50 = ema(df, length=50)

    if any(v != v for v in [high_20d, vol_20d_avg, ema_50]):  # NaN check
        return None

    breakout = close_today > high_20d
    volume_confirm = vol_today >= 2.0 * vol_20d_avg
    above_ema = close_today > ema_50

    if not (breakout and volume_confirm and above_ema):
        return None

    # Entry = today's close, SL = 20d high (now support), target = 1.5× the range
    sl = high_20d * 0.99
    target = close_today + 1.5 * (close_today - sl)

    return {
        "strategy": "breakout_retest",
        "entry_hint": round(close_today, 2),
        "sl_hint": round(sl, 2),
        "target_hint": round(target, 2),
        "raw_features": {
            "close": close_today,
            "high_20d": high_20d,
            "vol_today": vol_today,
            "vol_20d_avg": round(vol_20d_avg, 0),
            "vol_ratio": round(vol_today / vol_20d_avg, 2),
            "ema_50": round(ema_50, 2),
            "above_ema_50": above_ema,
            "candle_body": round(abs(close_today - open_today), 2),
        },
    }
