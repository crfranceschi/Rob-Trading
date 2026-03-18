"""
Testes unitários para o módulo de indicadores.
"""

import pandas as pd
import pytest

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from indicators import add_moving_averages, add_rsi, add_macd, add_bollinger_bands, add_atr


@pytest.fixture
def sample_ohlc():
    n = 100
    return pd.DataFrame({
        "Open": [100 + i * 0.5 for i in range(n)],
        "High": [101 + i * 0.5 for i in range(n)],
        "Low": [99 + i * 0.5 for i in range(n)],
        "Close": [100 + i * 0.5 for i in range(n)],
        "Volume": [1000] * n,
    })


def test_add_moving_averages(sample_ohlc):
    df = add_moving_averages(sample_ohlc, 10, 20)
    assert "ma_10" in df.columns
    assert "ma_20" in df.columns
    assert df["ma_10"].iloc[-1] > 0
    assert df["ma_20"].iloc[-1] > 0


def test_add_rsi(sample_ohlc):
    df = add_rsi(sample_ohlc, 14)
    assert "rsi_14" in df.columns
    assert df["rsi_14"].dropna().between(0, 100).all()


def test_add_macd(sample_ohlc):
    df = add_macd(sample_ohlc)
    assert "macd" in df.columns
    assert "macd_signal" in df.columns
    assert "macd_hist" in df.columns


def test_add_bollinger_bands(sample_ohlc):
    df = add_bollinger_bands(sample_ohlc, 20, 2.0)
    assert "bb_mid_20" in df.columns
    assert "bb_upper_20" in df.columns
    assert "bb_lower_20" in df.columns


def test_add_atr(sample_ohlc):
    df = add_atr(sample_ohlc, 14)
    assert "atr_14" in df.columns
    assert df["atr_14"].dropna().ge(0).all()
