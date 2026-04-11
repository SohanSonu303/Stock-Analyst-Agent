"""
Unit tests for src/tools/indicators.py
Uses fixture DataFrames — no network calls.
"""
import math
import numpy as np
import pandas as pd
import pytest

from src.tools.indicators import ema, sma, rsi, atr, volume_avg, fib_levels, relative_strength


def _make_df(closes: list[float], highs: list[float] | None = None, lows: list[float] | None = None, vols: list[float] | None = None) -> pd.DataFrame:
    n = len(closes)
    closes_arr = np.array(closes, dtype=float)
    return pd.DataFrame({
        "open":   closes_arr * 0.999,
        "high":   np.array(highs, dtype=float) if highs else closes_arr * 1.01,
        "low":    np.array(lows, dtype=float) if lows else closes_arr * 0.99,
        "close":  closes_arr,
        "volume": np.array(vols, dtype=float) if vols else np.ones(n) * 1_000_000,
    })


class TestEma:
    def test_returns_float(self):
        df = _make_df([100.0] * 60)
        result = ema(df, 50)
        assert isinstance(result, float)

    def test_constant_series_equals_value(self):
        df = _make_df([150.0] * 60)
        result = ema(df, 50)
        assert abs(result - 150.0) < 0.01

    def test_insufficient_data_returns_nan(self):
        df = _make_df([100.0] * 5)
        result = ema(df, 50)
        assert math.isnan(result)


class TestSma:
    def test_constant_series(self):
        df = _make_df([200.0] * 210)
        result = sma(df, 200)
        assert abs(result - 200.0) < 0.01

    def test_last_n_avg(self):
        closes = list(range(1, 11))  # 1..10, average = 5.5
        df = _make_df(closes)
        result = sma(df, 10)
        assert abs(result - 5.5) < 0.01


class TestRsi:
    def test_all_up_days_near_100(self):
        # Consistently rising prices → RSI near 100
        closes = [float(100 + i) for i in range(30)]
        df = _make_df(closes)
        result = rsi(df, 14)
        assert result > 70

    def test_all_down_days_near_0(self):
        closes = [float(100 - i) for i in range(30)]
        df = _make_df(closes)
        result = rsi(df, 14)
        assert result < 30


class TestAtr:
    def test_zero_range_returns_near_zero(self):
        # When high == low == close, ATR should be near zero
        closes = [100.0] * 20
        df = _make_df(closes, highs=[100.0] * 20, lows=[100.0] * 20)
        result = atr(df, 14)
        assert result < 1.0

    def test_fixed_range(self):
        # high=110, low=90 for all bars → ATR ≈ 20
        closes = [100.0] * 20
        df = _make_df(closes, highs=[110.0] * 20, lows=[90.0] * 20)
        result = atr(df, 14)
        assert 15.0 < result < 25.0


class TestVolumeAvg:
    def test_constant_volume(self):
        vols = [500_000.0] * 25
        df = _make_df([100.0] * 25, vols=vols)
        result = volume_avg(df, 20)
        assert abs(result - 500_000.0) < 1.0

    def test_insufficient_data(self):
        df = _make_df([100.0] * 5, vols=[1_000.0] * 5)
        result = volume_avg(df, 20)
        assert math.isnan(result)


class TestFibLevels:
    def test_golden_pocket_in_range(self):
        levels = fib_levels(swing_high=150.0, swing_low=100.0)
        assert levels["0.5"] == pytest.approx(125.0)
        assert levels["0.618"] == pytest.approx(150 - 0.618 * 50, rel=1e-3)

    def test_keys_present(self):
        levels = fib_levels(200.0, 100.0)
        for k in ("0.236", "0.382", "0.5", "0.618", "0.786"):
            assert k in levels


class TestRelativeStrength:
    def test_stock_outperforms(self):
        # Stock up 20%, index up 5% → RS ≈ +15
        stock_closes = [100.0] * 20 + [120.0]
        index_closes = [100.0] * 20 + [105.0]
        stock_df = _make_df(stock_closes)
        index_df = _make_df(index_closes)
        rs = relative_strength(stock_df, index_df, lookback=20)
        assert abs(rs - 15.0) < 0.5

    def test_stock_underperforms(self):
        stock_closes = [100.0] * 20 + [95.0]
        index_closes = [100.0] * 20 + [105.0]
        stock_df = _make_df(stock_closes)
        index_df = _make_df(index_closes)
        rs = relative_strength(stock_df, index_df, lookback=20)
        assert rs < 0
