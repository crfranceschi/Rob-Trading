"""
Verificação de conectividade: Brapi (dados de mercado) e MT5 (conta XP).
"""

from __future__ import annotations


def verify_brapi(token: str, test_ticker: str = "PETR4") -> dict:
    """
    Verifica se a API Brapi está acessível e retorna dados.
    Retorna: {ok: bool, message: str, details: dict}
    """
    if not token or not str(token).strip():
        return {"ok": False, "message": "Token Brapi não configurado", "details": {}}

    try:
        from brapi_client import get_quotes
        results = get_quotes([test_ticker], token, range_period="3mo", interval="1d")
        if not results:
            return {"ok": False, "message": "Brapi retornou vazio (token inválido ou limite?)", "details": {}}
        r = results[0]
        hdp = r.get("historicalDataPrice", [])
        if not hdp or len(hdp) < 30:
            return {
                "ok": False,
                "message": f"Dados insuficientes: {len(hdp) or 0} dias (precisa 30+)",
                "details": {"symbol": r.get("symbol"), "bars": len(hdp) if hdp else 0},
            }
        return {
            "ok": True,
            "message": f"Brapi OK — {len(hdp)} dias de histórico para {r.get('symbol', test_ticker)}",
            "details": {"symbol": r.get("symbol"), "bars": len(hdp)},
        }
    except Exception as e:
        return {"ok": False, "message": f"Erro Brapi: {e}", "details": {}}


def verify_mt5(login: str | int | None, server: str | None) -> dict:
    """
    Verifica se o MetaTrader 5 está aberto e acessível.
    Não faz login programático — usa conta já conectada no terminal.
    Retorna: {ok: bool, message: str, details: dict}
    """
    import platform
    is_mac = platform.system() == "Darwin"
    try:
        import MetaTrader5 as mt5
    except ImportError:
        if is_mac:
            return {
                "ok": False,
                "message": "MetaTrader5 Python não funciona no Mac. Use Windows (PC ou VM como Parallels) para ordens reais.",
                "details": {"platform": "macOS", "suggestion": "Windows ou VM"},
            }
        return {"ok": False, "message": "MetaTrader5 não instalado (pip install MetaTrader5)", "details": {}}

    if not mt5.initialize():
        err = mt5.last_error() or "desconhecido"
        return {
            "ok": False,
            "message": f"MT5 não conectado. Abra o MetaTrader 5 e faça login na conta XP. Erro: {err}",
            "details": {},
        }

    info = mt5.terminal_info()
    if info is None:
        mt5.shutdown()
        return {"ok": False, "message": "Terminal MT5 não disponível", "details": {}}

    account = mt5.account_info()
    mt5.shutdown()

    if account is None:
        return {"ok": False, "message": "Não logado no MT5. Faça login na sua conta XP no terminal.", "details": {}}

    cfg_login = str(login).strip() if login else ""
    acc_login = str(getattr(account, "login", ""))
    server_match = not cfg_login or (acc_login and cfg_login == acc_login)

    return {
        "ok": True,
        "message": f"MT5 OK — Conta {acc_login} ({getattr(account, 'server', '')})",
        "details": {
            "login": acc_login,
            "server": getattr(account, "server", ""),
            "balance": getattr(account, "balance", 0),
            "config_match": server_match,
        },
    }
