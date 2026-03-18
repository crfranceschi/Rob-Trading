"""
Cliente para API Cedro Technologies — Market Data e Trading (via XP).

Parceria Cedro/XP: https://www.cedrotech.com/blog/api-webservice-xp-investimentos/
Documentação: https://docs.cedrotech.com
API Trading: https://www.cedrotech.com/apis/api-trading/

A Cedro possui OMS (Order Management System) plugado à XP Investimentos.
Autenticação: POST /SignIn?login=X&password=Y → cookie JSessionId.
Market Data (cotações): GET /services/quotes/quote/{symbol}.

IMPORTANTE: Endpoints de envio/cancelamento de ordens requerem contrato
comercial com a Cedro e documentação completa (restrita a parceiros).
Use place_order_stub apenas após obter credenciais e specs da Cedro.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

import requests

# Documentação oficial: https://webfeeder.cedrotech.com/
CEDRO_BASE = "https://webfeeder.cedrotech.com"


class CedroAuthError(Exception):
    """Falha na autenticação Cedro."""

    pass


class CedroRequestError(Exception):
    """Erro na requisição à API Cedro."""

    pass


@dataclass
class CedroQuote:
    """Representa uma cotação retornada pela Cedro."""

    symbol: str
    last: float
    open: float
    high: float
    low: float
    previous: float
    volume: int | None = None
    time_update: str | None = None


class CedroClient:
    """
    Cliente para API Cedro Web Feeder.

    Funcionalidades documentadas publicamente:
    - SignIn (autenticação)
    - Cotações (quotes) de ações
    - Cotações de moedas (currencies)

    Envio de ordens: requer contrato com Cedro e documentação de parceiro.
    """

    def __init__(self, base_url: str | None = None):
        self._base = base_url or os.environ.get("CEDRO_BASE_URL", CEDRO_BASE)
        self._session: requests.Session | None = None

    def sign_in(self, login: str, password: str) -> bool:
        """
        Autentica na API Cedro. O cookie JSessionId é armazenado na sessão.

        Documentação: https://docs.cedrotech.com/reference/post_signin-4

        Args:
            login: Usuário (fornecido pela Cedro/corretora)
            password: Senha

        Returns:
            True se autenticado com sucesso

        Raises:
            CedroAuthError: se credenciais inválidas
        """
        self._session = requests.Session()
        resp = self._session.post(
            f"{self._base}/SignIn",
            params={"login": login, "password": password},
            timeout=30,
        )
        if not resp.ok:
            raise CedroAuthError(f"HTTP {resp.status_code}")

        try:
            result = resp.json()
        except Exception:
            result = resp.text

        if result is False or (isinstance(result, str) and result.lower() == "false"):
            raise CedroAuthError("Credenciais inválidas")

        return True

    def _ensure_session(self) -> requests.Session:
        if not self._session:
            login = os.environ.get("CEDRO_LOGIN", "")
            password = os.environ.get("CEDRO_PASSWORD", "")
            if not login or not password:
                raise CedroAuthError(
                    "Não autenticado. Chame sign_in() ou configure CEDRO_LOGIN e CEDRO_PASSWORD."
                )
            self.sign_in(login, password)
        return self._session

    def get_quotes(self, symbols: list[str]) -> list[dict[str, Any]]:
        """
        Obtém cotações de ações (market data).

        Endpoint: GET /services/quotes/quote/{symbol1}/{symbol2}/...
        Referência: python-cedro-client (https://github.com/pgrangeiro/python-cedro-client)

        Args:
            symbols: Lista de tickers (ex: ['VALE3', 'PETR4'])

        Returns:
            Lista de dicts com dados de cotação (symbol, lastTrade, open, high, low, previous, etc.)
        """
        if not symbols:
            return []

        session = self._ensure_session()
        path = "/".join(s.strip().lower() for s in symbols if s.strip())
        url = f"{self._base}/services/quotes/quote/{path}"

        resp = session.get(url, timeout=30)
        if not resp.ok:
            raise CedroRequestError(f"GET {url} → HTTP {resp.status_code}")

        data = resp.json()
        if not isinstance(data, list):
            data = [data]

        return data

    def get_quotes_parsed(self, symbols: list[str]) -> list[CedroQuote]:
        """Retorna cotações no formato CedroQuote."""
        raw = self.get_quotes(symbols)
        result: list[CedroQuote] = []
        for item in raw:
            symbol = (item.get("symbol") or item.get("Symbol") or "").upper()
            if not symbol:
                continue
            result.append(
                CedroQuote(
                    symbol=symbol,
                    last=float(item.get("lastTrade") or item.get("last") or 0),
                    open=float(item.get("open") or 0),
                    high=float(item.get("high") or 0),
                    low=float(item.get("low") or 0),
                    previous=float(item.get("previous") or 0),
                    volume=item.get("volume"),
                    time_update=item.get("timeUpdate") or item.get("time_update"),
                )
            )
        return result

    def get_currencies(self, symbols: list[str]) -> list[dict[str, Any]]:
        """
        Obtém cotações de moedas (dólar, euro etc.).

        Endpoint: GET /services/quotes-money/quote/{symbol1}/{symbol2}/...
        """
        if not symbols:
            return []

        session = self._ensure_session()
        path = "/".join(s.strip().lower() for s in symbols if s.strip())
        url = f"{self._base}/services/quotes-money/quote/{path}"

        resp = session.get(url, timeout=30)
        if not resp.ok:
            raise CedroRequestError(f"GET {url} → HTTP {resp.status_code}")

        data = resp.json()
        return data if isinstance(data, list) else [data]

    # --- Endpoints de Trading (stub — documentação restrita a parceiros) ---

    def place_order(
        self,
        symbol: str,
        side: str,
        quantity: int,
        price: float,
        **kwargs: Any,
    ) -> dict[str, Any]:
        """
        STUB: Envia ordem de compra/venda.

        O endpoint real e o formato de requisição requerem contrato com a Cedro
        e acesso à documentação de parceiros. Contato: cedrotech.com/contato/apis-cedro

        Raises:
            NotImplementedError: até implementação com specs da Cedro
        """
        raise NotImplementedError(
            "Envio de ordens via Cedro requer contrato comercial. "
            "Entre em contato: cedrotech.com/contato/apis-cedro ou +55 34 3239-0003"
        )

    def cancel_order(self, order_id: str) -> bool:
        """STUB: Cancela ordem."""
        raise NotImplementedError(
            "Cancelamento de ordens via Cedro requer contrato comercial."
        )

    def get_orders(self) -> list[dict[str, Any]]:
        """STUB: Consulta ordens do dia."""
        raise NotImplementedError(
            "Consulta de ordens via Cedro requer contrato comercial."
        )

    def get_positions(self) -> list[dict[str, Any]]:
        """STUB: Consulta posições."""
        raise NotImplementedError(
            "Consulta de posições via Cedro requer contrato comercial."
        )

    def get_balance(self) -> float:
        """STUB: Saldo disponível."""
        raise NotImplementedError(
            "Consulta de saldo via Cedro requer contrato comercial."
        )


def from_env() -> CedroClient | None:
    """
    Cria CedroClient com CEDRO_LOGIN e CEDRO_PASSWORD do ambiente.

    Returns None se não configurado.
    """
    if os.environ.get("CEDRO_LOGIN") and os.environ.get("CEDRO_PASSWORD"):
        return CedroClient()
    return None


if __name__ == "__main__":
    # Teste de autenticação e cotações (requer credenciais válidas)
    import sys

    client = from_env()
    if not client:
        print("Configure CEDRO_LOGIN e CEDRO_PASSWORD para testar")
        sys.exit(1)

    try:
        client.sign_in(
            os.environ["CEDRO_LOGIN"],
            os.environ["CEDRO_PASSWORD"],
        )
        quotes = client.get_quotes(["VALE3", "PETR4"])
        for q in quotes:
            print(q.get("symbol", "?"), "→", q.get("lastTrade", q.get("last")))
    except Exception as e:
        print(f"Erro: {e}")
        sys.exit(1)
