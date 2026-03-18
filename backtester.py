"""
Backtester: executa estratégias sobre dados históricos e calcula métricas.
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pandas as pd
import numpy as np
import yaml

from data_fetch import PriceDataRequest, download_price_history, select_top_assets
from indicators import add_moving_averages, add_rsi, add_macd, add_bollinger_bands, add_atr
from risk_management import RiskLimits, compute_position_size, compute_stop_loss, compute_take_profit
from order_execution import PaperTradingExecutor, Order, Position

from memory_learning import gerar_e_salvar_aprendizado
from strategies import MomentumStrategy, MeanReversionStrategy, HybridStrategy
from trading_engine import get_enabled_tickers


PROJECT_ROOT = Path(__file__).parent


def _load_config() -> dict:
    with (PROJECT_ROOT / "config.yaml").open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def _prepare_ohlc(config: dict) -> pd.DataFrame:
    """Baixa dados e adiciona indicadores."""
    tickers = get_enabled_tickers(config)
    if not tickers:
        tickers = ["PETR4.SA", "VALE3.SA", "AAPL", "MSFT"]

    token = os.environ.get("BRAPI_TOKEN") or (config.get("dashboard", {}) or {}).get("brapi_token", "")
    req = PriceDataRequest(
        tickers=tickers,
        period_days=90,
        period_years=1,
        interval="1d",
        brapi_token=token if token else None,
    )
    df = download_price_history(req)

    # Normalizar coluna de data
    if "Date" in df.columns:
        df = df.rename(columns={"Date": "date"})
    if "ticker" not in df.columns and len(tickers) == 1:
        df["ticker"] = tickers[0]
    if "ticker" not in df.columns:
        return pd.DataFrame()

    result = []
    for t in df["ticker"].unique():
        sub = df[df["ticker"] == t].copy()
        if "date" not in sub.columns:
            sub = sub.reset_index()
        sub = add_moving_averages(sub, 20, 50, price_col="Close")
        sub = add_rsi(sub, 14)
        sub = add_macd(sub)
        sub = add_bollinger_bands(sub, 20, 2.0)
        sub = add_atr(sub, 14)
        result.append(sub)
    if not result:
        return pd.DataFrame()
    return pd.concat(result, ignore_index=True)


def run_example_backtest(config: dict | None = None, strategy_name: str = "momentum") -> dict[str, Any]:
    """
    Executa backtest de demonstração com período curto e subconjunto de ativos.
    """
    config = config or _load_config()
    risk_cfg = config.get("risk", {})
    limits = RiskLimits(
        max_capital_per_trade_pct=risk_cfg.get("max_capital_per_trade_pct", 0.02),
        stop_loss_pct=risk_cfg.get("stop_loss_pct", 0.03),
        take_profit_rr=risk_cfg.get("take_profit_rr", 2.0),
    )
    capital = config.get("general", {}).get("initial_capital", 100_000.0)

    df = _prepare_ohlc(config)
    if df.empty:
        return {"error": "Sem dados suficientes para backtest."}

    df["date"] = pd.to_datetime(df["date"])
    dates = sorted(df["date"].unique())
    # Usar últimos 60 dias para demonstração rápida
    dates = dates[-60:] if len(dates) >= 60 else dates

    if strategy_name == "momentum":
        strategy = MomentumStrategy()
    elif strategy_name == "mean_reversion":
        strategy = MeanReversionStrategy()
    else:
        strategy = HybridStrategy()

    executor = PaperTradingExecutor(initial_capital=capital)
    equity_curve = [capital]
    closed_trades: list[dict[str, Any]] = []

    for d in dates:
        day_data = df[df["date"] <= d]
        data_by_ticker = {}
        for t in day_data["ticker"].unique():
            sub = day_data[day_data["ticker"] == t].drop_duplicates("date", keep="last")
            if len(sub) >= 50:
                data_by_ticker[t] = sub

        signals = strategy.generate_signals(data_by_ticker, {"global_sentiment_score": 0.0}, "moderado")
        prices_today = {t: day_data[day_data["ticker"] == t]["Close"].iloc[-1] for t in data_by_ticker}

        for ticker, sig in signals.items():
            if sig.action != "buy":
                continue
            pos = next((p for p in executor.get_positions() if p.ticker == ticker), None)
            if pos:
                continue
            price = prices_today.get(ticker)
            if not price or price <= 0:
                continue
            sub = data_by_ticker.get(ticker)
            atr_val = sub["atr_14"].iloc[-1] if sub is not None and "atr_14" in sub.columns else None
            stop = compute_stop_loss(price, atr_val, limits)
            qty = compute_position_size(executor.get_balance(), price, stop, limits)
            if qty > 0:
                executor.place_order(
                    Order(ticker=ticker, side="buy", quantity=qty, price=price, stop_loss=stop, strategy=strategy_name),
                    execution_price=price,
                )

        # Verificar stops e take-profits
        for pos in list(executor.get_positions()):
            p = prices_today.get(pos.ticker, pos.avg_price)
            exit_price = None
            if pos.stop_loss and p <= pos.stop_loss:
                exit_price = pos.stop_loss
            elif pos.take_profit and p >= pos.take_profit:
                exit_price = pos.take_profit
            if exit_price is not None:
                pnl_pct = (exit_price - pos.avg_price) / pos.avg_price * 100
                closed_trades.append({
                    "ticker": pos.ticker,
                    "pnl_pct": pnl_pct,
                    "strategy": pos.strategy or strategy_name,
                })
                executor.close_position(pos.ticker, pos.quantity, exit_price)

        equity_curve.append(executor.get_equity(prices_today))

    metrics = _compute_metrics(pd.Series(equity_curve))
    # Persistir para o dashboard
    import json
    (PROJECT_ROOT / "data").mkdir(exist_ok=True)
    with (PROJECT_ROOT / "data" / "equity_curve.json").open("w") as f:
        json.dump(equity_curve, f)

    # Registrar aprendizado do backtest
    if closed_trades:
        trades_df = pd.DataFrame(closed_trades)
        gerar_e_salvar_aprendizado(trades_df, tipo="backtest", dias=len(dates))

    return {"equity_curve": equity_curve, "metrics": metrics, "positions_closed": len(executor.get_positions()) == 0}


def _compute_metrics(equity: pd.Series) -> dict[str, float]:
    """Calcula Sharpe, Sortino, max drawdown e hit ratio (simplificado)."""
    ret = equity.pct_change().dropna()
    if ret.empty:
        return {"sharpe": 0.0, "sortino": 0.0, "max_drawdown": 0.0, "total_return": 0.0}

    rf = 0.0
    sharpe = (ret.mean() - rf) / ret.std() * np.sqrt(252) if ret.std() > 0 else 0.0
    neg_ret = ret[ret < 0]
    sortino = (ret.mean() - rf) / neg_ret.std() * np.sqrt(252) if len(neg_ret) and neg_ret.std() > 0 else 0.0
    rolling_max = equity.expanding().max()
    dd = (equity - rolling_max) / rolling_max.replace(0, 1)
    max_dd = dd.min()
    total_ret = (equity.iloc[-1] / equity.iloc[0] - 1.0) if equity.iloc[0] > 0 else 0.0

    return {
        "sharpe": float(sharpe),
        "sortino": float(sortino),
        "max_drawdown": float(max_dd),
        "total_return": float(total_ret),
    }
