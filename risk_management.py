"""
Gestão de risco: sizing de posição, stop-loss, take-profit,
limite de perda diária e drawdown máximo.

Este módulo garante que o robô nunca arrisque mais do que o
configurado em um único trade nem acumule perdas excessivas.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import pandas as pd


@dataclass
class RiskLimits:
    """
    Limites de risco configuráveis.

    - max_capital_per_trade_pct: máximo % do capital em um único trade (ex.: 1-2%)
    - stop_loss_pct: distância máxima até o stop em % (ex.: 2-5%)
    - take_profit_rr: razão risco/retorno mínima (ex.: 1:2 = alvo = 2x o risco)
    - daily_loss_limit_pct: ao atingir, pausa operações no dia
    - max_drawdown_pct: ao atingir, para o robô completamente
    - max_orders_per_day: máximo de novas ordens (compras) por dia (proteção extra)
    """

    max_capital_per_trade_pct: float = 0.02
    stop_loss_pct: float = 0.03
    take_profit_rr: float = 2.0
    daily_loss_limit_pct: float = 0.03
    max_drawdown_pct: float = 0.15
    max_orders_per_day: int = 20


def compute_position_size(
    capital: float,
    price: float,
    stop_price: float,
    limits: RiskLimits,
) -> int:
    """
    Calcula quantas ações comprar respeitando o % máximo do capital
    e a distância até o stop-loss.

    O tamanho é limitado pelo menor entre:
    1) Valor máximo por trade (capital * max_capital_per_trade_pct)
    2) Quantidade que, se o stop acionar, perde no máximo esse valor
    """
    max_value = capital * limits.max_capital_per_trade_pct
    if stop_price <= 0 or price <= 0:
        return 0
    risk_per_share = abs(price - stop_price)
    if risk_per_share <= 0:
        return 0
    max_risk_value = max_value  # simplificação: usamos o mesmo limite
    qty_by_risk = int(max_risk_value / risk_per_share) if risk_per_share > 0 else 0
    qty_by_capital = int(max_value / price) if price > 0 else 0
    return min(qty_by_risk, qty_by_capital) if (qty_by_risk and qty_by_capital) else 0


def compute_stop_loss(
    entry_price: float,
    atr: float | None,
    limits: RiskLimits,
    use_atr: bool = False,
    atr_multiplier: float = 2.0,
) -> float:
    """
    Define o preço de stop-loss dinamicamente.

    Pode usar ATR (volatilidade) ou percentual fixo.
    Abaixo do preço de entrada = stop para posição longa.
    """
    if use_atr and atr is not None and atr > 0:
        distance = atr * atr_multiplier
    else:
        distance = entry_price * limits.stop_loss_pct
    return entry_price - distance


def compute_take_profit(
    entry_price: float,
    stop_price: float,
    limits: RiskLimits,
) -> float:
    """
    Define o preço de take-profit com base na razão risco/retorno mínima.

    Ex.: risco = entry - stop = 3%, rr = 2 → alvo = 6% acima da entrada.
    """
    risk = entry_price - stop_price
    if risk <= 0:
        return entry_price * (1 + limits.stop_loss_pct * limits.take_profit_rr)
    target = risk * limits.take_profit_rr
    return entry_price + target


def check_daily_loss_limit(
    initial_capital: float,
    current_equity: float,
    daily_pnl: float,
    limits: RiskLimits,
) -> bool:
    """
    Retorna True se o limite de perda diária foi atingido (operar parado).
    """
    if initial_capital <= 0:
        return False
    daily_pct = daily_pnl / initial_capital
    return daily_pct <= -limits.daily_loss_limit_pct


def check_max_drawdown(
    equity_curve: pd.Series,
    limits: RiskLimits,
) -> bool:
    """
    Retorna True se o drawdown máximo foi ultrapassado.

    O drawdown é calculado em relação ao pico anterior da curva de capital.
    """
    if equity_curve.empty or len(equity_curve) < 2:
        return False
    rolling_max = equity_curve.expanding().max()
    drawdown = (equity_curve - rolling_max) / rolling_max.replace(0, 1)
    return drawdown.min() <= -limits.max_drawdown_pct


def can_open_new_trades(
    daily_pnl: float,
    initial_capital: float,
    equity_curve: pd.Series | None,
    limits: RiskLimits,
    orders_today: int = 0,
) -> tuple[bool, str]:
    """
    Verifica se o robô pode abrir novas posições.

    Retorna (pode_operar, motivo).
    """
    if check_daily_loss_limit(initial_capital, initial_capital + daily_pnl, daily_pnl, limits):
        return False, "Limite de perda diária atingido."
    if equity_curve is not None and check_max_drawdown(equity_curve, limits):
        return False, "Drawdown máximo atingido. Intervenção humana necessária."
    if orders_today >= limits.max_orders_per_day:
        return False, f"Limite de {limits.max_orders_per_day} ordens por dia atingido."
    return True, "OK"
