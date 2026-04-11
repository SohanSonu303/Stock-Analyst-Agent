"""
Relative Strength vs Nifty 50 Strategy
Trigger: Stock outperforms Nifty by ≥5% over 20 days AND on a red Nifty day the stock holds flat/green.
Psychology: Stocks that refuse to fall during market weakness = institutional accumulation.
"""
from __future__ import annotations

import pandas as pd

from src.tools.indicators import relative_strength, ema, atr


def scan(df: pd.DataFrame, index_df: pd.DataFrame) -> dict | None:
    if len(df) < 22 or len(index_df) < 22:
        return None

    close_today = float(df["close"].iloc[-1])
    open_today = float(df["open"].iloc[-1])

    nifty_today_ret = (
        float(index_df["close"].iloc[-1]) / float(index_df["close"].iloc[-2]) - 1
    ) * 100
    stock_today_ret = (close_today / float(df["close"].iloc[-2]) - 1) * 100

    rs = relative_strength(df, index_df, lookback=20)
    ema_50 = ema(df, length=50)
    atr_14 = atr(df, length=14)

    if rs != rs or ema_50 != ema_50 or atr_14 != atr_14:  # NaN
        return None

    nifty_red_day = nifty_today_ret < -0.3          # Nifty down >0.3%
    stock_resilient = stock_today_ret >= -0.5        # stock flat or green
    strong_rs = rs >= 5.0                            # outperforms by ≥5%
    above_ema = close_today > ema_50

    if not (nifty_red_day and stock_resilient and strong_rs and above_ema):
        return None

    sl = close_today - 1.5 * atr_14
    target = close_today + 2.5 * atr_14

    return {
        "strategy": "relative_strength",
        "entry_hint": round(close_today, 2),
        "sl_hint": round(sl, 2),
        "target_hint": round(target, 2),
        "raw_features": {
            "close": close_today,
            "rs_20d_vs_nifty": round(rs, 2),
            "nifty_today_pct": round(nifty_today_ret, 2),
            "stock_today_pct": round(stock_today_ret, 2),
            "ema_50": round(ema_50, 2),
            "atr_14": round(atr_14, 2),
        },
    }
