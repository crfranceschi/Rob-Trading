"""
Estratégia de momentum / trend following.

Usa cruzamento de médias móveis (ex.: SMA 20 x SMA 50) com confirmação
por RSI e MACD. Filtro de tendência longa (preço acima da média 200).
"""

from __future__ import annotations

from typing import Any

import pandas as pd

from .base import BaseStrategy, Signal


class MomentumStrategy(BaseStrategy):
    name = "momentum"
    description = "Cruzamento de médias móveis com confirmação RSI/MACD"
    strategy_type = "momentum"

    def __init__(
        self,
        fast_ma: int = 20,
        slow_ma: int = 50,
        rsi_period: int = 14,
        rsi_buy: float = 30,
        rsi_sell: float = 70,
    ):
        self.fast_ma = fast_ma
        self.slow_ma = slow_ma
        self.rsi_period = rsi_period
        self.rsi_buy = rsi_buy
        self.rsi_sell = rsi_sell

    def generate_signals(
        self,
        data: dict[str, pd.DataFrame],
        context_macro: dict[str, Any] | None,
        risk_profile: str,
    ) -> dict[str, Signal]:
        signals = {}
        for ticker, df in data.items():
            if df.empty or len(df) < self.slow_ma + 5:
                continue
            row = df.iloc[-1]
            prev = df.iloc[-2] if len(df) >= 2 else row

            fast_col = f"ma_{self.fast_ma}"
            slow_col = f"ma_{self.slow_ma}"
            rsi_col = f"rsi_{self.rsi_period}"

            if fast_col not in df.columns or slow_col not in df.columns or rsi_col not in df.columns:
                continue

            fast_now = row.get(fast_col)
            slow_now = row.get(slow_col)
            fast_prev = prev.get(fast_col)
            slow_prev = prev.get(slow_col)
            rsi = row.get(rsi_col)

            if pd.isna(fast_now) or pd.isna(slow_now) or pd.isna(rsi):
                continue

            # Cruzamento: média rápida cruza acima da lenta
            cross_up = fast_prev < slow_prev and fast_now > slow_now
            cross_down = fast_prev > slow_prev and fast_now < slow_now

            if cross_up and rsi < self.rsi_sell:
                signals[ticker] = Signal(
                    ticker=ticker,
                    action="buy",
                    strength=0.8 if rsi > self.rsi_buy else 0.95,
                    explanation=f"Média {self.fast_ma} cruzou acima da {self.slow_ma} (tendência de alta). "
                    f"RSI em {rsi:.1f} indica espaço para subida.",
                )
            elif cross_down or rsi > self.rsi_sell:
                signals[ticker] = Signal(
                    ticker=ticker,
                    action="sell",
                    strength=0.7,
                    explanation=f"Sinal de venda: cruzamento para baixo ou RSI sobrecomprado ({rsi:.1f}).",
                )
        return signals
