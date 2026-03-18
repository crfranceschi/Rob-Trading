"""
Abstração de execução de ordens: PaperTradingExecutor (simulação) e
XpApiExecutor (stub para integração futura com XP).

NUNCA enviamos ordens reais por padrão. O robô opera 100% em simulação.
"""

from __future__ import annotations

import os
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List

import pandas as pd


@dataclass
class Order:
    """Representa uma ordem de compra ou venda."""

    ticker: str
    side: str  # "buy" | "sell"
    quantity: int
    price: float
    stop_loss: float | None = None
    take_profit: float | None = None
    strategy: str = ""


@dataclass
class Position:
    """Representa uma posição aberta."""

    ticker: str
    quantity: int
    avg_price: float
    stop_loss: float | None
    take_profit: float | None
    strategy: str


class OrderExecutor(ABC):
    """
    Interface para execução de ordens.

    Implementações:
    - PaperTradingExecutor: simulação local com slippage e custos.
    - Mt5Executor: execução real via MetaTrader 5 (XP oferece MT5).
    - XpApiExecutor: stub para integração futura com XP Open Finance / Cedro.
    """

    @abstractmethod
    def place_order(self, order: Order, execution_price: float | None = None) -> bool:
        """Envia ordem. Em simulação, usa execution_price ou o preço da ordem."""
        pass

    @abstractmethod
    def close_position(self, ticker: str, quantity: int, price: float) -> bool:
        """Fecha (total ou parcialmente) uma posição."""
        pass

    @abstractmethod
    def get_positions(self) -> List[Position]:
        """Retorna posições abertas."""
        pass

    @abstractmethod
    def get_balance(self) -> float:
        """Retorna saldo disponível."""
        pass

    @abstractmethod
    def get_equity(self, current_prices: dict[str, float]) -> float:
        """Retorna patrimônio total (saldo + posições valorizadas)."""
        pass


class PaperTradingExecutor(OrderExecutor):
    """
    Executor de paper trading: simula ordens com slippage e custos.

    Usa preços de fechamento (OHLC) para simular execuções diárias.
    TODO: No futuro, dados podem vir de market data XP/Cedro.
    """

    def __init__(
        self,
        initial_capital: float,
        slippage_pct: float = 0.001,
        commission_pct: float = 0.0005,
    ):
        self._capital = initial_capital
        self._positions: dict[str, Position] = {}
        self._slippage = slippage_pct
        self._commission = commission_pct

    def _apply_slippage(self, price: float, side: str) -> float:
        if side == "buy":
            return price * (1 + self._slippage)
        return price * (1 - self._slippage)

    def _apply_commission(self, value: float) -> float:
        return value * self._commission

    def place_order(self, order: Order, execution_price: float | None = None) -> bool:
        # Validações de segurança: evitar ordens inválidas
        if not order.ticker or not isinstance(order.ticker, str) or len(order.ticker) > 20:
            return False
        if order.quantity <= 0 or order.quantity > 1_000_000:
            return False
        price = execution_price or order.price
        if not price or price <= 0 or price > 1_000_000:
            return False
        exec_price = self._apply_slippage(price, order.side)
        cost = exec_price * order.quantity
        fee = self._apply_commission(cost)

        if order.side == "buy":
            if cost + fee > self._capital:
                return False
            self._capital -= cost + fee
            existing = self._positions.get(order.ticker)
            if existing:
                total_qty = existing.quantity + order.quantity
                new_avg = (existing.avg_price * existing.quantity + exec_price * order.quantity) / total_qty
                self._positions[order.ticker] = Position(
                    ticker=order.ticker,
                    quantity=total_qty,
                    avg_price=new_avg,
                    stop_loss=order.stop_loss,
                    take_profit=order.take_profit,
                    strategy=order.strategy,
                )
            else:
                self._positions[order.ticker] = Position(
                    ticker=order.ticker,
                    quantity=order.quantity,
                    avg_price=exec_price,
                    stop_loss=order.stop_loss,
                    take_profit=order.take_profit,
                    strategy=order.strategy,
                )
        else:
            pos = self._positions.get(order.ticker)
            if not pos or pos.quantity < order.quantity:
                return False
            revenue = exec_price * order.quantity - self._apply_commission(exec_price * order.quantity)
            self._capital += revenue
            if pos.quantity == order.quantity:
                del self._positions[order.ticker]
            else:
                self._positions[order.ticker] = Position(
                    ticker=order.ticker,
                    quantity=pos.quantity - order.quantity,
                    avg_price=pos.avg_price,
                    stop_loss=pos.stop_loss,
                    take_profit=pos.take_profit,
                    strategy=pos.strategy,
                )
        return True

    def close_position(self, ticker: str, quantity: int, price: float) -> bool:
        return self.place_order(
            Order(ticker=ticker, side="sell", quantity=quantity, price=price),
            execution_price=price,
        )

    def get_positions(self) -> List[Position]:
        return list(self._positions.values())

    def get_balance(self) -> float:
        return self._capital

    def get_equity(self, current_prices: dict[str, float]) -> float:
        total = self._capital
        for pos in self._positions.values():
            p = current_prices.get(pos.ticker, pos.avg_price)
            total += pos.quantity * p
        return total


def create_executor_from_config(config: dict) -> OrderExecutor:
    """
    Cria o executor apropriado com base na configuração.

    - executor.type == "mt5" e mt5.login: Mt5Executor
    - caso contrário: PaperTradingExecutor
    """
    executor_cfg = config.get("executor", {})
    exec_type = executor_cfg.get("type", "simulation")
    mt5_cfg = config.get("mt5", {})

    if exec_type == "mt5" and mt5_cfg.get("enabled") and (mt5_cfg.get("login") or os.environ.get("MT5_LOGIN")):
        try:
            from mt5_executor import Mt5Executor
            return Mt5Executor(
                login=mt5_cfg.get("login"),
                server=mt5_cfg.get("server", "XMPT5-DEMO"),
            )
        except Exception:
            pass
    capital = config.get("general", {}).get("initial_capital", 100_000.0)
    return PaperTradingExecutor(initial_capital=capital)


class XpApiExecutor(OrderExecutor):
    """
    STUB: Integração futura com XP Investimentos.

    Para usar ordens reais no futuro, será necessário:
    1. Credenciais no portal developer.xpinc.com
    2. Open Finance para dados de conta/posição
    3. Parceiros (ex.: Cedro) para market data e execução

    NUNCA envie ordens reais sem ler documentação da XP e aceitar riscos.
    Este stub apenas documenta a interface esperada.
    """

    def place_order(self, order: Order, execution_price: float | None = None) -> bool:
        raise NotImplementedError(
            "XpApiExecutor é um stub. Use PaperTradingExecutor para simulação. "
            "Para integrar com XP, configure credenciais e APIs conforme documentação developer.xpinc.com"
        )

    def close_position(self, ticker: str, quantity: int, price: float) -> bool:
        raise NotImplementedError("XpApiExecutor é um stub. Use PaperTradingExecutor.")

    def get_positions(self) -> List[Position]:
        return []

    def get_balance(self) -> float:
        return 0.0

    def get_equity(self, current_prices: dict[str, float]) -> float:
        return 0.0
