"""
Fibonacci Golden Pocket (0.5–0.618) Pullback Strategy
Trigger: Recent rally followed by pullback into the 50–61.8% retracement zone, green candle today.
Psychology: Global algorithms place buy orders in the golden pocket creating a self-fulfilling bounce.
"""
from __future__ import annotations

import pandas as pd

from src.tools.indicators import fib_levels, atr, sma


def scan(df: pd.DataFrame, index_df: pd.DataFrame) -> dict | None:
    if len(df) < 63:
        return None

    close_today = float(df["close"].iloc[-1])
    open_today = float(df["open"].iloc[-1])
    high_today = float(df["high"].iloc[-1])
    low_today = float(df["low"].iloc[-1])

    sma_200 = sma(df, length=min(200, len(df)))
    atr_14 = atr(df, length=14)
    if sma_200 != sma_200 or atr_14 != atr_14:
        return None

    # Find the most significant swing high in the last 60 bars (6-month high)
    recent = df.iloc[-63:]
    swing_high = float(recent["high"].max())
    swing_high_idx = recent["high"].idxmax()

    # Swing low must be BEFORE the swing high (we look at the leg UP)
    # Find the lowest point in the 63 bars before the swing high
    prior_to_high = recent.loc[:swing_high_idx]
    if len(prior_to_high) < 5:
        return None
    swing_low = float(prior_to_high["low"].min())

    if swing_high <= swing_low:
        return None

    rally_size = swing_high - swing_low
    # Minimum rally of 10% to be meaningful
    if rally_size / swing_low < 0.10:
        return None

    levels = fib_levels(swing_high, swing_low)
    fib_50 = levels["0.5"]
    fib_618 = levels["0.618"]

    in_golden_pocket = fib_618 <= close_today <= fib_50
    green_candle = close_today > open_today
    above_swing_low = close_today > swing_low * 1.02  # not fallen through the base

    if not (in_golden_pocket and green_candle and above_swing_low):
        return None

    sl = fib_618 - 0.5 * atr_14
    target = swing_high  # previous swing high as target

    return {
        "strategy": "fib_pullback",
        "entry_hint": round(close_today, 2),
        "sl_hint": round(sl, 2),
        "target_hint": round(target, 2),
        "raw_features": {
            "close": close_today,
            "swing_high": round(swing_high, 2),
            "swing_low": round(swing_low, 2),
            "fib_50": round(fib_50, 2),
            "fib_618": round(fib_618, 2),
            "rally_pct": round(rally_size / swing_low * 100, 2),
            "atr_14": round(atr_14, 2),
            "in_golden_pocket": in_golden_pocket,
        },
    }
