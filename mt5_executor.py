"""
Executor de ordens via MetaTrader 5 — integração com XP Investimentos.

A XP oferece MT5 gratuito. Servidores:
- XMPT5-PRD: conta real
- XPMT5-DEMO: conta demo

O terminal MT5 deve estar instalado e aberto. O pacote Python se comunica
com o terminal via IPC (não funciona sem o MT5 em execução).

Documentação: https://mql5.com/en/docs/python_metatrader5
Pacote: pip install MetaTrader5
"""

from __future__ import annotations

import os
from typing import List

# Import Order/Position do order_execution para manter interface
from order_execution import Order, Position

try:
    import MetaTrader5 as mt5
except ImportError:
    mt5 = None  # type: ignore


class Mt5ExecutorError(Exception):
    """Erro na execução via MetaTrader 5."""

    pass


def _symbol_mt5(ticker: str) -> str:
    """
    Converte ticker do robô para formato MT5.
    XP/B3: pode ser PETR4, PETR4.SA ou conforme listado no Market Watch.
    """
    t = ticker.strip().upper()
    if "." not in t and not t.endswith(".SA"):
        return t
    return t


def _normalize_volume(symbol: str, quantity: float) -> float:
    """Ajusta volume ao lote mínimo do ativo (ações = 1, forex = 0.01 etc)."""
    if mt5 is None:
        return float(quantity)
    info = mt5.symbol_info(symbol)
    if info is None:
        return float(quantity)
    vol_min = getattr(info, "volume_min", 1.0) or 1.0
    vol_step = getattr(info, "volume_step", 1.0) or 1.0
    # Arredonda para o step
    steps = round(quantity / vol_step)
    vol = max(vol_min, steps * vol_step)
    return round(vol, 2)


class Mt5Executor:
    """
    Executor de ordens via MetaTrader 5 (XP Investimentos).

    Requer: terminal MT5 instalado, aberto e logado na conta XP.
    """

    def __init__(
        self,
        path: str | None = None,
        login: int | str | None = None,
        password: str | None = None,
        server: str | None = None,
    ):
        """
        Args:
            path: Caminho do terminal64.exe (opcional)
            login: Número da conta (opcional, usa conta já logada)
            password: Senha (opcional)
            server: Servidor (ex: XMPT5-PRD ou XPMT5-DEMO)
        """
        self._path = path or os.environ.get("MT5_TERMINAL_PATH", "")
        _login = login or os.environ.get("MT5_LOGIN")
        self._login = int(_login) if _login else None
        self._password = password or os.environ.get("MT5_PASSWORD", "")
        self._server = server or os.environ.get("MT5_SERVER", "XMPT5-DEMO")
        self._initialized = False

    def _ensure_connected(self) -> bool:
        if mt5 is None:
            raise Mt5ExecutorError(
                "MetaTrader5 não instalado. Execute: pip install MetaTrader5"
            )
        if self._initialized:
            return mt5.terminal_info() is not None
        if self._path:
            if not mt5.initialize(path=self._path):
                raise Mt5ExecutorError(f"Falha ao inicializar MT5: {mt5.last_error()}")
        else:
            if not mt5.initialize():
                raise Mt5ExecutorError(
                    f"Falha ao inicializar MT5. Terminal está aberto? {mt5.last_error()}"
                )
        if self._login and self._password:
            if not mt5.login(
                login=self._login,
                password=self._password,
                server=self._server,
            ):
                raise Mt5ExecutorError(f"Falha ao fazer login: {mt5.last_error()}")
        self._initialized = True
        return True

    def place_order(self, order: Order, execution_price: float | None = None) -> bool:
        if not order.ticker or order.quantity <= 0:
            return False
        self._ensure_connected()
        symbol = _symbol_mt5(order.ticker)
        if not mt5.symbol_select(symbol, True):
            return False
        tick = mt5.symbol_info_tick(symbol)
        if tick is None:
            return False
        price = execution_price or order.price
        vol = _normalize_volume(symbol, order.quantity)
        if vol <= 0:
            return False
        action = mt5.TRADE_ACTION_DEAL
        order_type = mt5.ORDER_TYPE_BUY if order.side == "buy" else mt5.ORDER_TYPE_SELL
        req_price = tick.ask if order.side == "buy" else tick.bid
        if price and price > 0:
            req_price = price
        info = mt5.symbol_info(symbol)
        filling = mt5.ORDER_FILLING_IOC
        if info and hasattr(info, "filling_mode"):
            # filling_mode bitmask: 1=IOC, 2=FOK, 4=Return
            mode = info.filling_mode
            if mode & 1:
                filling = mt5.ORDER_FILLING_IOC
            elif mode & 2:
                filling = mt5.ORDER_FILLING_FOK
            elif mode & 4:
                filling = mt5.ORDER_FILLING_RETURN
        request = {
            "action": action,
            "symbol": symbol,
            "volume": vol,
            "type": order_type,
            "price": req_price,
            "deviation": 20,
            "magic": 123456,
            "comment": order.strategy or "robot",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": filling,
        }
        if order.stop_loss and order.stop_loss > 0:
            request["sl"] = order.stop_loss
        if order.take_profit and order.take_profit > 0:
            request["tp"] = order.take_profit
        result = mt5.order_send(request)
        if result is None:
            return False
        return result.retcode == mt5.TRADE_RETCODE_DONE

    def close_position(self, ticker: str, quantity: int, price: float) -> bool:
        return self.place_order(
            Order(ticker=ticker, side="sell", quantity=quantity, price=price),
            execution_price=price,
        )

    def get_positions(self) -> List[Position]:
        self._ensure_connected()
        poss = mt5.positions_get()
        if poss is None:
            return []
        out: List[Position] = []
        for p in poss:
            out.append(
                Position(
                    ticker=p.symbol,
                    quantity=int(p.volume),
                    avg_price=p.price_open,
                    stop_loss=p.sl if p.sl else None,
                    take_profit=p.tp if p.tp else None,
                    strategy="",
                )
            )
        return out

    def get_balance(self) -> float:
        self._ensure_connected()
        acc = mt5.account_info()
        if acc is None:
            return 0.0
        return float(acc.balance)

    def get_equity(self, current_prices: dict[str, float]) -> float:
        self._ensure_connected()
        acc = mt5.account_info()
        if acc is None:
            return 0.0
        return float(acc.equity)

    def shutdown(self) -> None:
        if mt5 and self._initialized:
            mt5.shutdown()
            self._initialized = False


def create_mt5_executor(
    path: str | None = None,
    login: int | None = None,
    password: str | None = None,
    server: str | None = None,
):
    """
    Factory para Mt5Executor usando env ou parâmetros.
    """
    return Mt5Executor(path=path, login=login, password=password, server=server)
