"""
Classe base para todas as estratégias de trading.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

import pandas as pd


@dataclass
class Signal:
    """Sinal de compra, venda ou manutenção."""

    ticker: str
    action: str  # "buy" | "sell" | "hold"
    strength: float = 1.0  # 0-1, intensidade do sinal
    explanation: str = ""


class BaseStrategy(ABC):
    """
    Estratégia base com interface comum para geração de sinais.

    Cada estratégia deve implementar generate_signals retornando
    um dicionário {ticker: Signal}.
    """

    name: str = "base"
    description: str = ""
    strategy_type: str = ""

    @abstractmethod
    def generate_signals(
        self,
        data: dict[str, pd.DataFrame],
        context_macro: dict[str, Any] | None,
        risk_profile: str,
    ) -> dict[str, Signal]:
        """Gera sinais por ativo com base em dados e contexto."""
        pass
