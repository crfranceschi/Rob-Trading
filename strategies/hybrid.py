"""
Estratégia híbrida: tendência + volume + contexto macro (sentimento).

Combina sinais de tendência (médias) com filtros de volume e sentimento
de notícias. Ajusta agressividade conforme perfil de risco.
"""

from __future__ import annotations

from typing import Any

import pandas as pd

from .base import BaseStrategy, Signal
from .momentum import MomentumStrategy


class HybridStrategy(BaseStrategy):
    name = "hybrid"
    description = "Tendência + volume + sentimento de notícias"
    strategy_type = "hybrid"

    def __init__(self):
        self.momentum = MomentumStrategy()

    def generate_signals(
        self,
        data: dict[str, pd.DataFrame],
        context_macro: dict[str, Any] | None,
        risk_profile: str,
    ) -> dict[str, Signal]:
        base_signals = self.momentum.generate_signals(data, context_macro, risk_profile)
        filtered = {}

        sentiment = (context_macro or {}).get("global_sentiment_score", 0.0)
        # Sentimento muito negativo: reduzir exposição
        sentiment_mult = 1.0 if sentiment >= -0.3 else 0.5 if sentiment >= -0.6 else 0.0

        for ticker, signal in base_signals.items():
            if sentiment_mult <= 0 and signal.action == "buy":
                continue
            if signal.action == "buy":
                df = data.get(ticker)
                if df is not None and not df.empty and "Volume" in df.columns:
                    avg_vol = df["Volume"].tail(20).mean()
                    last_vol = df["Volume"].iloc[-1]
                    if avg_vol > 0 and last_vol < avg_vol * 0.5:
                        continue  # volume baixo, evitar entrada
                signal = Signal(
                    ticker=ticker,
                    action=signal.action,
                    strength=signal.strength * sentiment_mult,
                    explanation=signal.explanation + (
                        f" Contexto macro: sentimento {'neutro' if sentiment >= -0.3 else 'cauteloso'}."
                    ),
                )
            filtered[ticker] = signal

        return filtered
