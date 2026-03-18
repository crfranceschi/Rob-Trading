"""
Testes unitários para gestão de risco.
"""

import pandas as pd
import pytest

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from risk_management import (
    RiskLimits,
    compute_position_size,
    compute_stop_loss,
    compute_take_profit,
    check_daily_loss_limit,
    can_open_new_trades,
)


def test_compute_position_size():
    limits = RiskLimits(max_capital_per_trade_pct=0.02, stop_loss_pct=0.03)
    qty = compute_position_size(capital=100_000, price=50, stop_price=48.5, limits=limits)
    assert qty >= 0
    assert qty * 50 <= 100_000 * 0.02 * 1.5  # aproximado


def test_compute_stop_loss():
    limits = RiskLimits(stop_loss_pct=0.03)
    stop = compute_stop_loss(entry_price=100, atr=None, limits=limits)
    assert stop < 100
    assert stop >= 100 * 0.95


def test_compute_take_profit():
    limits = RiskLimits(stop_loss_pct=0.03, take_profit_rr=2.0)
    tp = compute_take_profit(entry_price=100, stop_price=97, limits=limits)
    assert tp > 100


def test_check_daily_loss_limit():
    limits = RiskLimits(daily_loss_limit_pct=0.03)
    assert check_daily_loss_limit(100_000, 97_000, -3_000, limits) is True
    assert check_daily_loss_limit(100_000, 98_000, -2_000, limits) is False


def test_can_open_new_trades():
    limits = RiskLimits()
    can, msg = can_open_new_trades(0, 100_000, None, limits)
    assert can is True
