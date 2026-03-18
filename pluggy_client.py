"""
Cliente Pluggy para leitura de investimentos (posição/saldo) da conta XP.

Documentação: https://docs.pluggy.ai
Cobertura XP: https://docs.pluggy.ai/docs/investments-open-finance-coverage
XP Banking = connector 602 (ações, ETFs, FIIs, renda fixa, fundos).

Fluxo:
1. Obter clientId e clientSecret em dashboard.pluggy.ai
2. Usuário conecta XP via Pluggy Connect Widget (retorna itemId)
3. Usar get_investments(api_key, item_id) para listar posições

IMPORTANTE: Dados vêm com defasagem D-1 ou D-2 (Open Finance).
Não usar para execução em tempo real.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

import requests

PLUGGY_BASE = "https://api.pluggy.ai"


@dataclass
class PluggyInvestment:
    """Representa um investimento retornado pela Pluggy."""

    id: str
    name: str
    code: str | None  # ticker para ações/FIIs/ETFs (ex: PETR4, GGRC11)
    type: str  # EQUITY, ETF, FIXED_INCOME, MUTUAL_FUND, etc.
    subtype: str | None
    balance: float
    quantity: float | None
    value: float | None  # preço/cota na data
    amount: float
    currency_code: str
    status: str
    date: str | None  # data de referência do valor


def get_api_key(client_id: str, client_secret: str) -> str:
    """
    Obtém API Key da Pluggy (válida por ~2h).

    Args:
        client_id: Client ID do dashboard.pluggy.ai
        client_secret: Client Secret do dashboard

    Returns:
        API Key para usar no header X-API-KEY

    Raises:
        requests.HTTPError: em caso de credenciais inválidas
    """
    resp = requests.post(
        f"{PLUGGY_BASE}/auth",
        json={"clientId": client_id, "clientSecret": client_secret},
        headers={"Content-Type": "application/json"},
        timeout=30,
    )
    resp.raise_for_status()
    data = resp.json()
    api_key = data.get("apiKey")
    if not api_key:
        raise ValueError("Resposta da Pluggy sem apiKey")
    return api_key


def list_investments(
    api_key: str,
    item_id: str,
    investment_type: str | None = None,
    page: int = 1,
    page_size: int = 100,
) -> dict[str, Any]:
    """
    Lista investimentos de um item (conexão com instituição).

    Args:
        api_key: API Key obtida em get_api_key
        item_id: UUID do item (conexão XP do usuário)
        investment_type: Filtro opcional (EQUITY, ETF, FIXED_INCOME, etc.)
        page: Página (default 1)
        page_size: Itens por página (default 100)

    Returns:
        Dict com page, total, totalPages, results (lista de investimentos)
    """
    params: dict[str, Any] = {
        "itemId": item_id,
        "page": page,
        "pageSize": page_size,
    }
    if investment_type:
        params["type"] = investment_type

    resp = requests.get(
        f"{PLUGGY_BASE}/investments",
        params=params,
        headers={"X-API-KEY": api_key},
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()


def fetch_all_investments(
    api_key: str,
    item_id: str,
    investment_type: str | None = None,
) -> list[dict[str, Any]]:
    """
    Busca todos os investimentos (com paginação automática).

    Returns:
        Lista de dicts no formato da API Pluggy
    """
    all_results: list[dict[str, Any]] = []
    page = 1

    while True:
        data = list_investments(
            api_key, item_id,
            investment_type=investment_type,
            page=page,
            page_size=100,
        )
        results = data.get("results", [])
        all_results.extend(results)

        total_pages = data.get("totalPages", 1)
        if page >= total_pages:
            break
        page += 1

    return all_results


def parse_investment(raw: dict[str, Any]) -> PluggyInvestment:
    """Converte dict da API em PluggyInvestment."""
    return PluggyInvestment(
        id=raw.get("id", ""),
        name=raw.get("name", ""),
        code=raw.get("code"),
        type=raw.get("type", "OTHER"),
        subtype=raw.get("subtype"),
        balance=float(raw.get("balance", 0) or 0),
        quantity=raw.get("quantity"),
        value=raw.get("value"),
        amount=float(raw.get("amount", 0) or 0),
        currency_code=raw.get("currencyCode", "BRL"),
        status=raw.get("status", "ACTIVE"),
        date=raw.get("date"),
    )


def get_equity_positions(
    api_key: str,
    item_id: str,
) -> list[PluggyInvestment]:
    """
    Retorna apenas investimentos de renda variável (ações, ETFs, FIIs, BDRs).

    Útil para sincronizar com posições do robô.
    """
    types_to_fetch = ["EQUITY", "ETF"]
    positions: list[PluggyInvestment] = []

    for inv_type in types_to_fetch:
        raw_list = fetch_all_investments(api_key, item_id, investment_type=inv_type)
        for raw in raw_list:
            inv = parse_investment(raw)
            if inv.status == "ACTIVE" and inv.balance > 0:
                positions.append(inv)

    return positions


def get_total_balance(api_key: str, item_id: str) -> float:
    """Soma o saldo (balance) de todos os investimentos do item."""
    all_inv = fetch_all_investments(api_key, item_id)
    return sum(
        float(inv.get("balance", 0) or 0)
        for inv in all_inv
        if inv.get("status") == "ACTIVE"
    )


def create_connect_token(
    api_key: str,
    client_user_id: str | None = None,
    webhook_url: str | None = None,
    avoid_duplicates: bool = True,
) -> str:
    """
    Cria token para inicializar o Pluggy Connect Widget no frontend.

    O usuário usa esse token para conectar a XP; após a conexão,
    um item é criado e o itemId pode ser obtido via webhook ou
    listando items do clientUserId.

    Returns:
        accessToken para passar ao widget
    """
    payload: dict[str, Any] = {"options": {}}
    if client_user_id:
        payload["options"]["clientUserId"] = client_user_id
    if webhook_url:
        payload["options"]["webhookUrl"] = webhook_url
    if avoid_duplicates:
        payload["options"]["avoidDuplicates"] = avoid_duplicates

    if not payload["options"]:
        payload = {}

    resp = requests.post(
        f"{PLUGGY_BASE}/connect_token",
        json=payload,
        headers={"X-API-KEY": api_key, "Content-Type": "application/json"},
        timeout=30,
    )
    resp.raise_for_status()
    data = resp.json()
    return data.get("accessToken", "")


# --- Uso com variáveis de ambiente ---


def from_env() -> tuple[str, str] | None:
    """
    Retorna (client_id, client_secret) das variáveis PLUGGY_CLIENT_ID e PLUGGY_CLIENT_SECRET.

    Returns None se não configurado.
    """
    cid = os.environ.get("PLUGGY_CLIENT_ID", "").strip()
    sec = os.environ.get("PLUGGY_CLIENT_SECRET", "").strip()
    if cid and sec:
        return (cid, sec)
    return None


def get_positions_for_robot(
    client_id: str | None = None,
    client_secret: str | None = None,
    item_id: str | None = None,
) -> list[tuple[str, int, float]]:
    """
    Retorna posições em formato compatível com o robô: [(ticker, quantidade, preço_medio)].

    Usa variáveis de ambiente se client_id/secret/item_id não forem passados.
    Ticker é o campo code (ex: PETR4, GGRC11) ou name quando code vazio.

    Returns:
        Lista de (ticker, quantity, avg_price)
    """
    creds = from_env() if not (client_id and client_secret) else (client_id, client_secret)
    if not creds:
        return []

    cid, sec = creds
    item = item_id or os.environ.get("PLUGGY_ITEM_ID", "").strip()
    if not item:
        return []

    try:
        api_key = get_api_key(cid, sec)
        positions = get_equity_positions(api_key, item)
    except Exception:
        return []

    result: list[tuple[str, int, float]] = []
    for inv in positions:
        ticker = (inv.code or inv.name or "").strip().upper()
        if not ticker:
            continue
        qty = int(inv.quantity or 0) if inv.quantity is not None else 0
        if qty <= 0:
            continue
        # Preço médio aproximado = balance/quantity quando value não disponível
        price = inv.value if inv.value and inv.value > 0 else (inv.balance / qty if qty else 0)
        result.append((ticker, qty, float(price)))
    return result


if __name__ == "__main__":
    # Teste rápido: configure PLUGGY_CLIENT_ID, PLUGGY_CLIENT_SECRET, PLUGGY_ITEM_ID
    import sys

    creds = from_env()
    item = os.environ.get("PLUGGY_ITEM_ID", "").strip()
    if not creds:
        print("Configure PLUGGY_CLIENT_ID e PLUGGY_CLIENT_SECRET")
        sys.exit(1)
    if not item:
        print("Configure PLUGGY_ITEM_ID (UUID da conexão XP)")
        sys.exit(1)

    try:
        api_key = get_api_key(creds[0], creds[1])
        total = get_total_balance(api_key, item)
        positions = get_equity_positions(api_key, item)
        print(f"Patrimônio total: R$ {total:,.2f}")
        print(f"Posições renda variável: {len(positions)}")
        for p in positions[:10]:
            print(f"  {p.code or p.name}: {p.quantity} @ R$ {p.balance:,.2f}")
    except Exception as e:
        print(f"Erro: {e}")
        sys.exit(1)
