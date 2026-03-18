"""
Memória e aprendizado incremental: persistência de trades e modelos
para aprender com a experiência e ajustar filtros.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

DATA_DIR = Path("data")
APRENDIZADOS_PATH = DATA_DIR / "aprendizados.json"
DB_PATH = DATA_DIR / "trades.db"
MODELS_DIR = DATA_DIR / "models"
MODELS_DIR.mkdir(parents=True, exist_ok=True)

_ESTRATEGIA_NOMES = {
    "momentum": "Momentum (tendência)",
    "mean_reversion": "Reversão à média",
    "hybrid": "Híbrida",
}


def save_trade(trade: dict[str, Any]) -> None:
    """Salva um trade no histórico (append em CSV para simplicidade)."""
    DATA_DIR.mkdir(exist_ok=True)
    path = DATA_DIR / "trades.csv"
    row = pd.DataFrame([trade])
    if path.exists():
        row.to_csv(path, mode="a", header=False, index=False)
    else:
        row.to_csv(path, mode="w", header=True, index=False)


def load_trades() -> pd.DataFrame:
    """Carrega histórico de trades."""
    path = DATA_DIR / "trades.csv"
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path)


def save_explanation(explanation: dict[str, Any]) -> None:
    """Append em explanations_log.json para modo explicar."""
    path = DATA_DIR / "explanations_log.json"
    path.parent.mkdir(exist_ok=True)
    records = []
    if path.exists():
        with path.open("r", encoding="utf-8") as f:
            try:
                records = json.load(f)
            except json.JSONDecodeError:
                records = []
    records.append({**explanation, "timestamp": datetime.now().isoformat()})
    with path.open("w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)


def build_features_for_ml(trades_df: pd.DataFrame) -> pd.DataFrame:
    """
    Constrói features para modelos de ML a partir do histórico.

    Inclui: indicadores no momento da entrada, volatilidade, estratégia,
    dia da semana, resultado do trade (target).
    """
    if trades_df.empty:
        return pd.DataFrame()
    df = trades_df.copy()
    if "entry_rsi" in df.columns and "pnl_pct" in df.columns:
        df["target"] = (df["pnl_pct"] > 0).astype(int)
    return df


def train_simple_model(trades_df: pd.DataFrame) -> Any:
    """
    Treina um modelo simples (RandomForest) para prever sucesso do trade.

    Re-treino periódico deve chamar esta função com dados acumulados.
    """
    try:
        from sklearn.ensemble import RandomForestClassifier
    except ImportError:
        return None
    X = build_features_for_ml(trades_df)
    if X.empty or "target" not in X.columns:
        return None
    feature_cols = [c for c in X.columns if c not in ("target", "ticker", "timestamp", "pnl_pct")]
    if not feature_cols:
        return None
    X_clean = X[feature_cols].fillna(0)
    y = X["target"]
    model = RandomForestClassifier(n_estimators=50, max_depth=5, random_state=42)
    model.fit(X_clean, y)
    return model


def predict_success_probability(model: Any, features: dict[str, float]) -> float:
    """Retorna probabilidade estimada de sucesso (0-1) ou 0.5 se modelo indisponível."""
    if model is None:
        return 0.5
    try:
        import numpy as np
        X = pd.DataFrame([features])
        return float(model.predict_proba(X)[0][1])
    except Exception:
        return 0.5


# --- Histórico de aprendizados (repositório consultável) ---


def _gerar_resumo_didatico(trades_df: pd.DataFrame, tipo: str, dias: int | None = None) -> tuple[str, str]:
    """
    Gera resumo e detalhes didáticos a partir dos trades.
    Retorna (resumo_curto, detalhes_completos).
    """
    if trades_df.empty:
        return (
            "Nenhum trade realizado no período.",
            "Execute simulações e backtests para o robô gerar aprendizados.",
        )
    n = len(trades_df)
    wins = (trades_df["pnl_pct"] > 0).sum() if "pnl_pct" in trades_df.columns else 0
    win_rate = (wins / n * 100) if n > 0 else 0
    pnl_medio = trades_df["pnl_pct"].mean() if "pnl_pct" in trades_df.columns else 0
    pnl_total = trades_df["pnl_pct"].sum() if "pnl_pct" in trades_df.columns else 0

    # Melhor e pior estratégia
    melhor_strat = ""
    pior_strat = ""
    if "strategy" in trades_df.columns:
        agg = trades_df.groupby("strategy")["pnl_pct"].agg(["mean", "count"])
        agg = agg[agg["count"] >= 2]
        if not agg.empty:
            melhor = agg["mean"].idxmax()
            pior = agg["mean"].idxmin()
            melhor_strat = _ESTRATEGIA_NOMES.get(str(melhor), str(melhor))
            pior_strat = _ESTRATEGIA_NOMES.get(str(pior), str(pior))

    contexto = f"últimos {dias} dias" if dias else "período"
    resumo = f"Win rate de {win_rate:.0f}% em {n} trades ({contexto})."
    if melhor_strat and pior_strat and melhor_strat != pior_strat:
        resumo += f" {melhor_strat} performou melhor que {pior_strat}."

    linhas = [
        f"**Resumo:** {n} operações com taxa de acerto de {win_rate:.1f}%.",
        f"**Retorno médio por trade:** {pnl_medio:+.2f}%.",
        f"**Retorno acumulado:** {pnl_total:+.2f}%.",
    ]
    if melhor_strat:
        linhas.append(f"**Estratégia que mais lucrou:** {melhor_strat}.")
    if pior_strat and pior_strat != melhor_strat:
        linhas.append(f"**Estratégia que mais perdeu:** {pior_strat}.")
    linhas.append("")
    linhas.append("**O que isso significa?** O robô usa essas métricas para ajustar filtros nas próximas simulações.")
    detalhes = "\n".join(linhas)
    return resumo, detalhes


def save_aprendizado(
    resumo: str,
    detalhes: str,
    tipo: str = "simulacao",
    dias: int | None = None,
    dados_extras: dict[str, Any] | None = None,
) -> None:
    """
    Salva um aprendizado no repositório, organizado por data.
    """
    DATA_DIR.mkdir(exist_ok=True)
    agora = datetime.now()
    registro = {
        "id": agora.strftime("%Y%m%d_%H%M%S"),
        "data": agora.strftime("%Y-%m-%d"),
        "data_iso": agora.isoformat(),
        "resumo": resumo,
        "detalhes": detalhes,
        "tipo": tipo,
        "dias": dias,
        "dados": dados_extras or {},
    }
    registros = []
    if APRENDIZADOS_PATH.exists():
        try:
            with APRENDIZADOS_PATH.open("r", encoding="utf-8") as f:
                registros = json.load(f)
        except (json.JSONDecodeError, OSError):
            registros = []
    registros.append(registro)
    with APRENDIZADOS_PATH.open("w", encoding="utf-8") as f:
        json.dump(registros, f, ensure_ascii=False, indent=2)


def load_aprendizados() -> list[dict[str, Any]]:
    """Carrega todos os aprendizados, ordenados por data (mais recente primeiro)."""
    if not APRENDIZADOS_PATH.exists():
        return []
    try:
        with APRENDIZADOS_PATH.open("r", encoding="utf-8") as f:
            registros = json.load(f)
    except (json.JSONDecodeError, OSError):
        return []
    return sorted(registros, key=lambda x: x.get("data_iso", ""), reverse=True)


def gerar_e_salvar_aprendizado(
    trades_df: pd.DataFrame,
    tipo: str = "simulacao",
    dias: int | None = None,
) -> None:
    """Analisa os trades, gera resumo didático e salva no repositório."""
    resumo, detalhes = _gerar_resumo_didatico(trades_df, tipo, dias)
    dados = {}
    if not trades_df.empty and "strategy" in trades_df.columns:
        agg = trades_df.groupby("strategy")["pnl_pct"].agg(["mean", "count", "sum"])
        dados["por_estrategia"] = agg.to_dict()
    save_aprendizado(resumo, detalhes, tipo=tipo, dias=dias, dados_extras=dados)
