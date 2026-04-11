"""
yfinance OHLCV fetcher with parquet disk cache.
One file per (ticker, date) — skip re-download within the same trading day.
"""
from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd
import yfinance as yf

from src.config import settings


def _cache_path(ticker: str) -> Path:
    today = date.today().isoformat()
    safe = ticker.replace(".", "_").replace("^", "IDX_")
    return settings.cache_path / f"{safe}_{today}.parquet"


def fetch_ohlcv(ticker: str, period: str = "6mo", interval: str = "1d") -> pd.DataFrame:
    """Return OHLCV DataFrame for a ticker. Uses disk cache keyed by ticker+date."""
    path = _cache_path(ticker)
    if path.exists():
        return pd.read_parquet(path)

    df = yf.Ticker(ticker).history(period=period, interval=interval, auto_adjust=True)
    if df.empty:
        return df

    # Normalise column names to lowercase
    df.columns = [c.lower() for c in df.columns]
    df.index = pd.to_datetime(df.index).tz_localize(None)
    df = df[["open", "high", "low", "close", "volume"]].dropna()

    df.to_parquet(path)
    return df


def fetch_index(symbol: str = "^NSEI") -> pd.DataFrame:
    """Convenience wrapper for benchmark index (Nifty 50 by default)."""
    return fetch_ohlcv(symbol, period="6mo", interval="1d")
