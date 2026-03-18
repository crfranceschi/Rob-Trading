"""
Cliente para a API Brapi.dev - cotações e dados de mercado em tempo real.

Documentação: https://brapi.dev/docs/acoes
"""

from __future__ import annotations

import os
from typing import Any

import requests


BRAPI_BASE = "https://brapi.dev/api"


def _ticker_for_brapi(ticker: str) -> str:
    """Brapi usa PETR4 (sem .SA). Remove sufixo .SA se presente."""
    if ticker.upper().endswith(".SA"):
        return ticker[:-3]
    return ticker


def get_quotes(
    tickers: list[str],
    token: str,
    range_period: str = "1d",
    interval: str = "1d",
) -> list[dict[str, Any]]:
    """
    Busca cotações de um ou mais ativos via Brapi.

    Args:
        tickers: Lista de tickers (ex: PETR4, VALE3 ou PETR4.SA)
        token: Token de autenticação Brapi
        range_period: 1d, 5d, 1mo, 3mo, 6mo, 1y, 2y, 5y, max
        interval: 1m, 5m, 15m, 1d, 1wk, 1mo

    Returns:
        Lista de objetos com close, change, changePercent, volume, etc.
    """
    t_list = [_ticker_for_brapi(t) for t in tickers if t.strip()]
    if not t_list:
        return []
    tickers_str = ",".join(t_list)
    url = f"{BRAPI_BASE}/quote/{tickers_str}"
    params = {"token": token, "range": range_period, "interval": interval}
    try:
        r = requests.get(url, params=params, timeout=15)
        r.raise_for_status()
        data = r.json()
        results = data.get("results", [])
        if isinstance(results, dict):
            results = [results]
        return results if results else []
    except requests.RequestException as e:
        return []


def get_quote_list(
    token: str,
    search: str = "",
    sort_by: str = "volume",
    sort_order: str = "desc",
    limit: int = 20,
    page: int = 1,
    stock_type: str = "stock",
    sector: str = "",
) -> dict[str, Any]:
    """
    Lista cotações de múltiplos ativos com filtros.

    Args:
        token: Token Brapi
        search: Busca parcial por ticker
        sort_by: name, close, change, volume, market_cap_basic, sector
        sort_order: asc, desc
        limit: Itens por página
        page: Número da página
        stock_type: stock, fund, bdr
        sector: Filtro por setor (ex: Finance, Energy Minerals)
    """
    url = f"{BRAPI_BASE}/quote/list"
    params = {
        "token": token,
        "sortBy": sort_by,
        "sortOrder": sort_order,
        "limit": limit,
        "page": page,
        "type": stock_type,
    }
    if search:
        params["search"] = search
    if sector:
        params["sector"] = sector
    try:
        r = requests.get(url, params=params, timeout=15)
        r.raise_for_status()
        return r.json()
    except requests.RequestException:
        return {"stocks": [], "indexes": []}


def get_index_quote(token: str, index: str = "^BVSP") -> dict[str, Any] | None:
    """Retorna cotação do Ibovespa ou outro índice."""
    results = get_quotes([index], token, range_period="1d")
    return results[0] if results else None


def get_historical_ohlc(
    tickers: list[str],
    token: str,
    range_period: str = "1mo",
    interval: str = "1d",
) -> list[dict[str, Any]]:
    """
    Busca histórico OHLC via Brapi. Retorna lista de dicts por ticker,
    cada um com symbol e historicalDataPrice (lista de {date, open, high, low, close, volume}).
    """
    from datetime import datetime

    results = []
    # Brapi falha ao misturar BR e US; buscar em lotes separados
    br = [t for t in tickers if t.upper().endswith(".SA")]
    us = [t for t in tickers if not t.upper().endswith(".SA")]
    for batch in (br, us):
        for t in batch:
            r = get_quotes([t], token, range_period=range_period, interval=interval)
            if r and "historicalDataPrice" in r[0]:
                results.append(r[0])
    return results
