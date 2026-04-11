"""
Thin pandas-ta wrappers that return plain Python scalars / dicts.
The LLM never sees raw DataFrames — only the pre-computed values returned here.
"""
from __future__ import annotations

import pandas as pd
import pandas_ta as ta


def ema(df: pd.DataFrame, length: int) -> float:
    """Latest EMA value."""
    series = ta.ema(df["close"], length=length)
    if series is None or series.empty:
        return float("nan")
    return float(series.iloc[-1])


def sma(df: pd.DataFrame, length: int) -> float:
    """Latest SMA value."""
    series = ta.sma(df["close"], length=length)
    if series is None or series.empty:
        return float("nan")
    return float(series.iloc[-1])


def rsi(df: pd.DataFrame, length: int = 14) -> float:
    """Latest RSI value."""
    series = ta.rsi(df["close"], length=length)
    if series is None or series.empty:
        return float("nan")
    return float(series.iloc[-1])


def atr(df: pd.DataFrame, length: int = 14) -> float:
    """Latest ATR value."""
    series = ta.atr(df["high"], df["low"], df["close"], length=length)
    if series is None or series.empty:
        return float("nan")
    return float(series.iloc[-1])


def volume_avg(df: pd.DataFrame, length: int = 20) -> float:
    """Simple moving average of volume over last N bars."""
    if len(df) < length:
        return float("nan")
    return float(df["volume"].iloc[-length:].mean())


def fib_levels(swing_high: float, swing_low: float) -> dict[str, float]:
    """Fibonacci retracement levels from a swing high to swing low (rally)."""
    rng = swing_high - swing_low
    return {
        "0.236": swing_high - 0.236 * rng,
        "0.382": swing_high - 0.382 * rng,
        "0.5":   swing_high - 0.5   * rng,
        "0.618": swing_high - 0.618 * rng,
        "0.786": swing_high - 0.786 * rng,
    }


def relative_strength(stock_df: pd.DataFrame, index_df: pd.DataFrame, lookback: int = 20) -> float:
    """
    Mansfield-style relative strength: percentage outperformance of stock vs index
    over the last `lookback` bars. Positive = outperforming.
    """
    if len(stock_df) < lookback + 1 or len(index_df) < lookback + 1:
        return float("nan")

    stock_ret = (stock_df["close"].iloc[-1] / stock_df["close"].iloc[-lookback - 1] - 1) * 100
    index_ret = (index_df["close"].iloc[-1] / index_df["close"].iloc[-lookback - 1] - 1) * 100
    return round(float(stock_ret - index_ret), 4)
