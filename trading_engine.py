"""
Trading engine: orquestra estratégias, risk management, contexto macro
e execução de ordens em modo simulado.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from data_fetch import PriceDataRequest, download_price_history
from indicators import add_moving_averages, add_rsi, add_macd, add_bollinger_bands, add_atr
from risk_management import RiskLimits, compute_position_size, compute_stop_loss, compute_take_profit, can_open_new_trades
from order_execution import PaperTradingExecutor, Order, create_executor_from_config
from context_macro import get_context_macro
from memory_learning import save_trade, save_explanation, gerar_e_salvar_aprendizado, load_trades

from strategies import MomentumStrategy, MeanReversionStrategy, HybridStrategy


PROJECT_ROOT = Path(__file__).parent


def _load_config() -> dict:
    with (PROJECT_ROOT / "config.yaml").open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def get_enabled_tickers(config: dict) -> list[str]:
    """Retorna lista de tickers habilitados nos 3 grupos (BR, USA, dividendos)."""
    groups = config.get("assets", {}).get("asset_groups", {})
    if not groups:
        b3 = config.get("assets", {}).get("b3_candidates", ["PETR4.SA", "VALE3.SA"])[:10]
        glob = config.get("assets", {}).get("global_candidates", ["AAPL", "MSFT"])[:10]
        return list(dict.fromkeys(b3 + glob))
    tickers = []
    for g in groups.values():
        te = g.get("tickers_enabled", {})
        for t, enabled in te.items():
            if enabled:
                tickers.append(t)
    return list(dict.fromkeys(tickers))


def _prepare_data(config: dict, days: int = 60, use_brapi: bool = True) -> tuple[dict[str, pd.DataFrame], list[str]]:
    tickers = get_enabled_tickers(config)
    if not tickers:
        tickers = ["PETR4.SA", "VALE3.SA", "AAPL", "MSFT"]

    token = os.environ.get("BRAPI_TOKEN") or (config.get("dashboard", {}) or {}).get("brapi_token") or ""
    req = PriceDataRequest(
        tickers=tickers,
        period_days=max(days + 30, 90),
        period_years=1,
        interval="1d",
        brapi_token=token if use_brapi and token else None,
    )
    df = download_price_history(req)
    if "Date" in df.columns:
        df = df.rename(columns={"Date": "date"})
    if "ticker" not in df.columns and len(tickers) == 1:
        df["ticker"] = tickers[0]

    data_by_ticker = {}
    for t in df["ticker"].unique():
        sub = df[df["ticker"] == t].copy()
        sub = add_moving_averages(sub, 20, 50, price_col="Close")
        sub = add_rsi(sub, 14)
        sub = add_macd(sub)
        sub = add_bollinger_bands(sub, 20, 2.0)
        sub = add_atr(sub, 14)
        if len(sub) >= 50:
            data_by_ticker[t] = sub
    return data_by_ticker, list(data_by_ticker.keys())


def run_simulation(config: dict | None = None, days: int = 60) -> dict[str, Any]:
    """
    Executa simulação diária: percorre os últimos `days` dias e aplica
    estratégias ativas com paper trading.

    SEGURANÇA: Opera apenas em modo simulação. Ordens reais não são enviadas.
    """
    config = config or _load_config()
    mode = config.get("mode", "simulation")
    if mode != "simulation":
        return {"error": "Modo real desativado. O robô opera apenas em simulação. Altere config para mode: simulation."}
    risk_cfg = config.get("risk", {})
    limits = RiskLimits(
        max_capital_per_trade_pct=risk_cfg.get("max_capital_per_trade_pct", 0.02),
        stop_loss_pct=risk_cfg.get("stop_loss_pct", 0.03),
        take_profit_rr=risk_cfg.get("take_profit_rr", 2.0),
        daily_loss_limit_pct=risk_cfg.get("daily_loss_limit_pct", 0.03),
        max_drawdown_pct=risk_cfg.get("max_drawdown_pct", 0.15),
        max_orders_per_day=risk_cfg.get("max_orders_per_day", 20),
    )
    capital = config.get("general", {}).get("initial_capital", 100_000.0)
    explain_mode = config.get("dashboard", {}).get("explain_mode_default", True)

    strategies = []
    if config.get("strategies", {}).get("momentum", {}).get("enabled", True):
        strategies.append(MomentumStrategy())
    if config.get("strategies", {}).get("mean_reversion", {}).get("enabled", True):
        strategies.append(MeanReversionStrategy())
    if config.get("strategies", {}).get("hybrid", {}).get("enabled", True):
        strategies.append(HybridStrategy())

    data_by_ticker, tickers = _prepare_data(config, days=days)
    if not data_by_ticker:
        return {"error": "Sem dados suficientes."}

    df_all = pd.concat(data_by_ticker.values(), ignore_index=True)
    df_all["date"] = pd.to_datetime(df_all["date"])
    dates = sorted(df_all["date"].unique())[-days:]

    executor = PaperTradingExecutor(initial_capital=capital)
    equity_curve = [capital]
    context = get_context_macro()

    daily_events = []  # para visualização passo a passo
    for d in dates:
        day_data = {t: data_by_ticker[t][data_by_ticker[t]["date"] <= d] for t in tickers}
        day_data = {t: sub.drop_duplicates("date", keep="last") for t, sub in day_data.items() if len(sub) >= 50}

        prices_today = {t: day_data[t]["Close"].iloc[-1] for t in day_data}
        equity = executor.get_equity(prices_today)
        equity_curve.append(equity)

        event_today = {"date": str(d), "equity": equity, "signals": [], "orders": [], "closed": [], "positions": []}

        # PnL do dia: variação desde o início do dia (equity atual vs equity anterior)
        daily_pnl = (equity_curve[-1] - equity_curve[-2]) if len(equity_curve) >= 2 else 0.0
        orders_today = 0
        can_open, msg = can_open_new_trades(daily_pnl, capital, pd.Series(equity_curve), limits, orders_today)
        if not can_open:
            event_today["blocked"] = msg
            daily_events.append(event_today)
            continue

        blocked_orders = False
        for strategy in strategies:
            if blocked_orders:
                break
            signals = strategy.generate_signals(day_data, context, "moderado")
            for ticker, sig in signals.items():
                if blocked_orders:
                    break
                event_today["signals"].append({"ticker": ticker, "action": sig.action, "explanation": sig.explanation})
                if sig.action != "buy":
                    continue
                pos = next((p for p in executor.get_positions() if p.ticker == ticker), None)
                if pos:
                    continue
                price = prices_today.get(ticker)
                if not price or price <= 0:
                    continue
                sub = day_data.get(ticker)
                atr_val = sub["atr_14"].iloc[-1] if sub is not None and "atr_14" in sub.columns else None
                stop = compute_stop_loss(price, atr_val, limits)
                tp = compute_take_profit(price, stop, limits)
                qty = compute_position_size(executor.get_balance(), price, stop, limits)
                if qty > 0:
                    can_open, msg = can_open_new_trades(daily_pnl, capital, pd.Series(equity_curve), limits, orders_today)
                    if not can_open:
                        blocked_orders = True
                        break
                    executor.place_order(
                        Order(ticker=ticker, side="buy", quantity=qty, price=price, stop_loss=stop, take_profit=tp, strategy=strategy.name),
                        execution_price=price,
                    )
                    orders_today += 1
                    event_today["orders"].append({"ticker": ticker, "side": "buy", "qty": qty, "price": price, "reason": sig.explanation})
                    if explain_mode:
                        save_explanation({
                            "ticker": ticker,
                            "action": "buy",
                            "explanation": sig.explanation,
                            "price": price,
                            "quantity": qty,
                        })

        event_today["positions"] = [{"ticker": p.ticker, "qty": p.quantity, "avg": p.avg_price} for p in executor.get_positions()]
        for pos in list(executor.get_positions()):
            p = prices_today.get(pos.ticker, pos.avg_price)
            if pos.stop_loss and p <= pos.stop_loss:
                executor.close_position(pos.ticker, pos.quantity, pos.stop_loss)
                pnl = (pos.stop_loss / pos.avg_price - 1) * 100
                save_trade({"ticker": pos.ticker, "pnl_pct": pnl, "strategy": pos.strategy})
                event_today["closed"].append({"ticker": pos.ticker, "reason": "stop_loss", "pnl_pct": pnl})
            elif pos.take_profit and p >= pos.take_profit:
                executor.close_position(pos.ticker, pos.quantity, pos.take_profit)
                pnl = (pos.take_profit / pos.avg_price - 1) * 100
                save_trade({"ticker": pos.ticker, "pnl_pct": pnl, "strategy": pos.strategy})
                event_today["closed"].append({"ticker": pos.ticker, "reason": "take_profit", "pnl_pct": pnl})

        daily_events.append(event_today)

    import json
    (PROJECT_ROOT / "data").mkdir(exist_ok=True)
    with (PROJECT_ROOT / "data" / "equity_curve.json").open("w") as f:
        json.dump(equity_curve, f)
    with (PROJECT_ROOT / "data" / "simulation_events.json").open("w", encoding="utf-8") as f:
        json.dump(daily_events, f, ensure_ascii=False, indent=2)

    # Registrar aprendizado: últimos trades desta simulação
    n_closed = sum(len(ev.get("closed", [])) for ev in daily_events)
    if n_closed > 0:
        trades_df = load_trades()
        if not trades_df.empty:
            trades_desta_simul = trades_df.tail(n_closed)
            gerar_e_salvar_aprendizado(trades_desta_simul, tipo="simulacao", dias=days)

    return {
        "equity_curve": equity_curve,
        "final_equity": executor.get_equity(prices_today) if tickers else capital,
        "positions": [{"ticker": p.ticker, "qty": p.quantity, "avg": p.avg_price} for p in executor.get_positions()],
        "daily_events": daily_events,
    }


def run_live(config: dict | None = None) -> dict[str, Any]:
    """
    Executa o robô em modo real: usa dados atuais, gera sinais e envia ordens
    reais via MT5. Terminal MT5 deve estar aberto e logado. Modo simulação foi desativado.
    """
    config = config or _load_config()
    mode = config.get("mode", "simulation")
    mt5_cfg = config.get("mt5", {})
    is_real = mode == "mt5" and mt5_cfg.get("enabled")

    # Obrigatório: conta XP configurada e MT5 funcionando
    if not is_real:
        return {
            "error": "Configure conta XP em Configurações: marque 'Usar conta XP' e salve. Modo simulação foi desativado.",
            "mode": "live",
        }
    # Verificar acesso à conta antes de prosseguir
    try:
        from verify_connections import verify_mt5
        r = verify_mt5(mt5_cfg.get("login"), mt5_cfg.get("server"))
        if not r["ok"]:
            return {"error": r["message"], "mode": "live"}
    except ImportError:
        import platform
        if platform.system() == "Darwin":
            return {
                "error": "MetaTrader5 Python não funciona no Mac. Para ordens reais: use um PC Windows ou VM (Parallels/VMware) com MT5.",
                "mode": "live",
            }
        return {
            "error": "MetaTrader5 não instalado. Execute: pip install MetaTrader5",
            "mode": "live",
        }

    executor = create_executor_from_config(config)

    risk_cfg = config.get("risk", {})
    limits = RiskLimits(
        max_capital_per_trade_pct=risk_cfg.get("max_capital_per_trade_pct", 0.02),
        stop_loss_pct=risk_cfg.get("stop_loss_pct", 0.03),
        take_profit_rr=risk_cfg.get("take_profit_rr", 2.0),
        daily_loss_limit_pct=risk_cfg.get("daily_loss_limit_pct", 0.03),
        max_drawdown_pct=risk_cfg.get("max_drawdown_pct", 0.15),
        max_orders_per_day=risk_cfg.get("max_orders_per_day", 20),
    )
    explain_mode = config.get("dashboard", {}).get("explain_mode_default", True)

    strategies = []
    if config.get("strategies", {}).get("momentum", {}).get("enabled", True):
        strategies.append(MomentumStrategy())
    if config.get("strategies", {}).get("mean_reversion", {}).get("enabled", True):
        strategies.append(MeanReversionStrategy())
    if config.get("strategies", {}).get("hybrid", {}).get("enabled", True):
        strategies.append(HybridStrategy())

    data_by_ticker, tickers = _prepare_data(config, days=90)
    if not data_by_ticker:
        token = config.get("dashboard", {}).get("brapi_token") or os.environ.get("BRAPI_TOKEN") or ""
        return {
            "error": "Sem dados de preços de mercado. Verifique: (1) Token Brapi em Configurações, (2) conexão com a internet.",
            "mode": "live",
            "hint": "Token Brapi presente" if token else "Token Brapi ausente",
        }

    day_data = {}
    prices_today = {}
    for t in tickers:
        sub = data_by_ticker[t].drop_duplicates("date", keep="last").tail(60)
        if len(sub) >= 50:
            day_data[t] = sub
            prices_today[t] = float(sub["Close"].iloc[-1])

    if not day_data:
        return {
            "error": "Poucos dados históricos para calcular indicadores (RSI, MACD, etc). Aguarde ou reduza a lista de ativos.",
            "mode": "live",
        }

    context = get_context_macro()
    capital = executor.get_balance() if is_real else config.get("general", {}).get("initial_capital", 100_000.0)
    equity = executor.get_equity(prices_today)
    equity_curve = [equity]

    orders_placed = []
    closed_today = []

    for strategy in strategies:
        signals = strategy.generate_signals(day_data, context, "moderado")
        for ticker, sig in signals.items():
            if sig.action != "buy":
                continue
            pos = next((p for p in executor.get_positions() if p.ticker == ticker), None)
            if pos:
                continue
            price = prices_today.get(ticker)
            if not price or price <= 0:
                continue
            sub = day_data.get(ticker)
            atr_val = sub["atr_14"].iloc[-1] if sub is not None and "atr_14" in sub.columns else None
            stop = compute_stop_loss(price, atr_val, limits)
            tp = compute_take_profit(price, stop, limits)
            qty = compute_position_size(executor.get_balance(), price, stop, limits)
            if qty <= 0:
                continue
            daily_pnl = 0.0
            can_open, msg = can_open_new_trades(daily_pnl, capital, pd.Series(equity_curve), limits, len(orders_placed))
            if not can_open:
                break
            ok = executor.place_order(
                Order(ticker=ticker, side="buy", quantity=qty, price=price, stop_loss=stop, take_profit=tp, strategy=strategy.name),
                execution_price=price,
            )
            if ok:
                orders_placed.append({"ticker": ticker, "side": "buy", "qty": qty, "price": price})
                if explain_mode:
                    save_explanation({
                        "ticker": ticker,
                        "action": "buy",
                        "explanation": sig.explanation,
                        "price": price,
                        "quantity": qty,
                    })

    for pos in list(executor.get_positions()):
        p = prices_today.get(pos.ticker, pos.avg_price)
        if pos.stop_loss and p <= pos.stop_loss:
            executor.close_position(pos.ticker, pos.quantity, pos.stop_loss)
            pnl = (pos.stop_loss / pos.avg_price - 1) * 100
            save_trade({"ticker": pos.ticker, "pnl_pct": pnl, "strategy": pos.strategy})
            closed_today.append({"ticker": pos.ticker, "reason": "stop_loss", "pnl_pct": pnl})
        elif pos.take_profit and p >= pos.take_profit:
            executor.close_position(pos.ticker, pos.quantity, pos.take_profit)
            pnl = (pos.take_profit / pos.avg_price - 1) * 100
            save_trade({"ticker": pos.ticker, "pnl_pct": pnl, "strategy": pos.strategy})
            closed_today.append({"ticker": pos.ticker, "reason": "take_profit", "pnl_pct": pnl})

    return {
        "mode": "live",
        "real_orders": is_real,
        "orders_placed": orders_placed,
        "closed": closed_today,
        "positions": [{"ticker": p.ticker, "qty": p.quantity, "avg": p.avg_price} for p in executor.get_positions()],
        "equity": executor.get_equity(prices_today),
    }
