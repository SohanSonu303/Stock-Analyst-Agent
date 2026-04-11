"""
Unit tests for src/strategies/*.py
Each strategy gets a handcrafted DataFrame that SHOULD match and one that SHOULDN'T.
No network calls, no LLM.
"""
import numpy as np
import pandas as pd
import pytest

from src.strategies.breakout_retest import scan as scan_breakout
from src.strategies.ema_pullback import scan as scan_ema
from src.strategies.relative_strength import scan as scan_rs
from src.strategies.volume_climax import scan as scan_climax
from src.strategies.fib_pullback import scan as scan_fib


def _df(n: int, close_val: float = 100.0, vol: float = 1_000_000.0) -> pd.DataFrame:
    """Base DataFrame with n bars at a constant price."""
    closes = np.full(n, close_val, dtype=float)
    return pd.DataFrame({
        "open":   closes * 0.999,
        "high":   closes * 1.005,
        "low":    closes * 0.995,
        "close":  closes,
        "volume": np.full(n, vol, dtype=float),
    })


def _index_df(n: int, close_val: float = 22000.0) -> pd.DataFrame:
    return _df(n, close_val=close_val, vol=10_000_000.0)


# ── Breakout & Retest ─────────────────────────────────────────────────────────

class TestBreakoutRetest:
    def _make_match(self) -> pd.DataFrame:
        """Last 21 bars at 100, today closes at 110 with 3x volume — above EMA."""
        n = 55  # need 50 bars for EMA-50
        df = _df(n, close_val=100.0)
        # Push today's bar to break out
        df.loc[df.index[-1], "close"] = 110.0
        df.loc[df.index[-1], "high"]  = 112.0
        df.loc[df.index[-1], "volume"] = 3_000_000.0  # 3x avg
        return df

    def test_matches(self):
        df = self._make_match()
        index = _index_df(55)
        result = scan_breakout(df, index)
        assert result is not None
        assert result["strategy"] == "breakout_retest"
        assert result["entry_hint"] > 100.0

    def test_no_match_low_volume(self):
        df = self._make_match()
        # Volume same as avg → no breakout
        df.loc[df.index[-1], "volume"] = 1_000_000.0
        index = _index_df(55)
        result = scan_breakout(df, index)
        assert result is None

    def test_no_match_below_ema(self):
        """If today's close is below EMA-50, no match."""
        n = 55
        df = _df(n, close_val=100.0)
        # EMA-50 is ~100; close today at 95 (below)
        df.loc[df.index[-1], "close"] = 95.0
        df.loc[df.index[-1], "volume"] = 3_000_000.0
        index = _index_df(55)
        result = scan_breakout(df, index)
        assert result is None


# ── EMA Pullback ──────────────────────────────────────────────────────────────

class TestEmaPullback:
    def _make_match(self) -> pd.DataFrame:
        """Uptrending stock (above 200 SMA), today's low touches 50 EMA, closes green."""
        n = 210
        # Slowly rising series so 200 SMA < current price
        closes = np.linspace(90, 120, n, dtype=float)
        df = pd.DataFrame({
            "open":   closes * 0.999,
            "high":   closes * 1.01,
            "low":    closes * 0.985,
            "close":  closes,
            "volume": np.full(n, 1_000_000.0),
        })
        # Today: close is green, and low touches the ~50 EMA region
        # At n=210, close ≈ 120, ema_50 ≈ 117. Set low to touch it.
        df.loc[df.index[-1], "low"]   = 117.0
        df.loc[df.index[-1], "close"] = 119.5   # green vs open ~119.8 → use open at 118
        df.loc[df.index[-1], "open"]  = 118.0
        return df

    def test_matches(self):
        df = self._make_match()
        index = _index_df(210)
        result = scan_ema(df, index)
        assert result is not None
        assert result["strategy"] == "ema_pullback"

    def test_no_match_red_candle(self):
        df = self._make_match()
        df.loc[df.index[-1], "close"] = 116.0  # red candle
        df.loc[df.index[-1], "open"]  = 118.0
        result = scan_ema(df, _index_df(210))
        assert result is None

    def test_no_match_insufficient_data(self):
        df = _df(100)  # less than 201 rows
        result = scan_ema(df, _index_df(100))
        assert result is None


# ── Relative Strength ─────────────────────────────────────────────────────────

class TestRelativeStrength:
    def _make_match(self) -> tuple[pd.DataFrame, pd.DataFrame]:
        """Stock up 15% in 20 days, Nifty down 0.5% today, stock flat today."""
        n = 25
        # Stock: 20d return of +15%
        stock_closes = np.full(n, 100.0)
        stock_closes[-21] = 86.0  # so 20d return = (100-86)/86 ≈ 16%
        # Today stock is flat
        stock_closes[-1] = 100.0
        stock_closes[-2] = 100.0

        # Index: down 0.5% today
        idx_closes = np.full(n, 22000.0)
        idx_closes[-1] = 21890.0  # -0.5%
        idx_closes[-2] = 22000.0

        stock_df = pd.DataFrame({
            "open":   stock_closes * 0.999,
            "high":   stock_closes * 1.005,
            "low":    stock_closes * 0.995,
            "close":  stock_closes,
            "volume": np.full(n, 1_000_000.0),
        })
        idx_df = pd.DataFrame({
            "open":   idx_closes * 0.999,
            "high":   idx_closes * 1.002,
            "low":    idx_closes * 0.998,
            "close":  idx_closes,
            "volume": np.full(n, 10_000_000.0),
        })
        return stock_df, idx_df

    def test_matches(self):
        stock_df, idx_df = self._make_match()
        result = scan_rs(stock_df, idx_df)
        assert result is not None
        assert result["strategy"] == "relative_strength"

    def test_no_match_nifty_green(self):
        stock_df, idx_df = self._make_match()
        # Nifty is green today → no match
        idx_df.loc[idx_df.index[-1], "close"] = 22100.0
        result = scan_rs(stock_df, idx_df)
        assert result is None


# ── Volume Climax ─────────────────────────────────────────────────────────────

class TestVolumeClimax:
    def _make_match(self) -> pd.DataFrame:
        n = 130
        closes = np.full(n, 150.0)
        closes[:63] = np.linspace(200, 150, 63)  # downtrend → stock at 6m low
        vols = np.full(n, 500_000.0)
        vols[-1] = 5_000_000.0  # today = highest volume

        df = pd.DataFrame({
            "open":   closes * 1.002,   # red candle (open > close)
            "high":   closes * 1.01,
            "low":    closes * 0.99,
            "close":  closes,
            "volume": vols,
        })
        # Small body — doji-like
        df.loc[df.index[-1], "open"]  = 151.0
        df.loc[df.index[-1], "close"] = 150.5  # tiny body
        df.loc[df.index[-1], "high"]  = 155.0
        df.loc[df.index[-1], "low"]   = 147.0
        return df

    def test_matches(self):
        df = self._make_match()
        result = scan_climax(df, _index_df(130))
        assert result is not None
        assert result["strategy"] == "volume_climax"

    def test_no_match_not_highest_volume(self):
        df = self._make_match()
        # Add an even higher volume bar in the past
        df.loc[df.index[-50], "volume"] = 10_000_000.0
        result = scan_climax(df, _index_df(130))
        assert result is None


# ── Fib Golden Pocket ─────────────────────────────────────────────────────────

class TestFibPullback:
    def _make_match(self) -> pd.DataFrame:
        n = 70
        # Rally from 100 to 150 (swing high), now pulled back to ~125 (50% level)
        closes = np.full(n, 100.0)
        # Rising leg: bars 0-40
        closes[:40] = np.linspace(100, 150, 40)
        # Pullback: bars 40-69 → settle near 50% = 125
        closes[40:] = np.linspace(150, 125, 30)

        df = pd.DataFrame({
            "open":   closes * 0.998,
            "high":   closes * 1.005,
            "low":    closes * 0.995,
            "close":  closes,
            "volume": np.full(n, 1_000_000.0),
        })
        # Today is green (close > open)
        df.loc[df.index[-1], "open"]  = 124.0
        df.loc[df.index[-1], "close"] = 125.5
        return df

    def test_matches(self):
        df = self._make_match()
        result = scan_fib(df, _index_df(70))
        assert result is not None
        assert result["strategy"] == "fib_pullback"

    def test_no_match_outside_golden_pocket(self):
        df = self._make_match()
        # Price above 50% level (already bounced past golden pocket)
        df.loc[df.index[-1], "close"] = 138.0
        df.loc[df.index[-1], "open"]  = 136.0
        result = scan_fib(df, _index_df(70))
        assert result is None

    def test_no_match_red_candle(self):
        df = self._make_match()
        df.loc[df.index[-1], "open"]  = 127.0
        df.loc[df.index[-1], "close"] = 124.0  # red
        result = scan_fib(df, _index_df(70))
        assert result is None
