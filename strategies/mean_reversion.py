"""
Estratégia de mean reversion (reversão à média).

Usa Bandas de Bollinger e RSI em regiões extremas: compra quando
preço encosta na banda inferior e RSI sobrevendido; venda quando
encosta na banda superior e RSI sobrecomprado.
"""

from __future__ import annotations

from typing import Any

import pandas as pd

from .base import BaseStrategy, Signal


class MeanReversionStrategy(BaseStrategy):
    name = "mean_reversion"
    description = "Bandas de Bollinger e RSI em extremos"
    strategy_type = "mean_reversion"

    def __init__(
        self,
        bb_period: int = 20,
        bb_std: float = 2.0,
        rsi_period: int = 14,
        rsi_oversold: float = 30,
        rsi_overbought: float = 70,
    ):
        self.bb_period = bb_period
        self.bb_std = bb_std
        self.rsi_period = rsi_period
        self.rsi_oversold = rsi_oversold
        self.rsi_overbought = rsi_overbought

    def generate_signals(
        self,
        data: dict[str, pd.DataFrame],
        context_macro: dict[str, Any] | None,
        risk_profile: str,
    ) -> dict[str, Signal]:
        signals = {}
        for ticker, df in data.items():
            if df.empty or len(df) < self.bb_period + 5:
                continue
            row = df.iloc[-1]

            lower = f"bb_lower_{self.bb_period}"
            upper = f"bb_upper_{self.bb_period}"
            rsi_col = f"rsi_{self.rsi_period}"

            if lower not in df.columns or upper not in df.columns or rsi_col not in df.columns:
                continue

            close = row["Close"]
            lower_val = row.get(lower)
            upper_val = row.get(upper)
            rsi = row.get(rsi_col)

            if pd.isna(lower_val) or pd.isna(upper_val) or pd.isna(rsi):
                continue

            # Compra: preço na banda inferior + RSI sobrevendido
            if close <= lower_val * 1.01 and rsi < self.rsi_oversold:
                signals[ticker] = Signal(
                    ticker=ticker,
                    action="buy",
                    strength=0.9,
                    explanation=f"Preço na banda inferior de Bollinger e RSI sobrevendido ({rsi:.1f}). "
                    "Possível reversão de alta.",
                )
            # Venda: preço na banda superior + RSI sobrecomprado
            elif close >= upper_val * 0.99 and rsi > self.rsi_overbought:
                signals[ticker] = Signal(
                    ticker=ticker,
                    action="sell",
                    strength=0.8,
                    explanation=f"Preço na banda superior e RSI sobrecomprado ({rsi:.1f}). "
                    "Considerar realização de lucro.",
                )
        return signals
