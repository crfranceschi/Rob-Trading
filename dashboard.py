"""
Dashboard educacional em Streamlit para acompanhar o robô de trading.

Páginas: Visão Geral, Operações em Andamento, Histórico de Trades,
Melhores Ações do Dia, Aprendizado e Insights, Configurações.

Integração Brapi para cotações em tempo real.
"""

from __future__ import annotations

import os
import time
from pathlib import Path

import streamlit as st
import pandas as pd
import yaml
import plotly.graph_objects as go

from brapi_client import get_quotes, get_quote_list, get_index_quote
from memory_learning import load_aprendizados

# Ícones minimalistas SVG (estilo TradingView/Lucide) - 18x18, stroke 2
_ICONS = {
    "chart": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#787b86" stroke-width="2"><path d="M3 3v18h18"/><path d="M18 9l-5 5-4-4-3 3"/></svg>',
    "analytics": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#787b86" stroke-width="2"><rect x="3" y="12" width="4" height="8"/><rect x="10" y="8" width="4" height="12"/><rect x="17" y="4" width="4" height="16"/></svg>',
    "robot": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#787b86" stroke-width="2"><rect x="4" y="10" width="16" height="10" rx="2"/><path d="M9 14h6"/><path d="M12 10V6"/><path d="M8 6h8"/></svg>',
    "settings": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#787b86" stroke-width="2"><circle cx="12" cy="12" r="3"/><path d="M12 1v2M12 21v2M4.22 4.22l1.42 1.42M18.36 18.36l1.42 1.42M1 12h2M21 12h2M4.22 19.78l1.42-1.42M18.36 5.64l1.42-1.42"/></svg>',
    "list": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#787b86" stroke-width="2"><line x1="8" y1="6" x2="21" y2="6"/><line x1="8" y1="12" x2="21" y2="12"/><line x1="8" y1="18" x2="21" y2="18"/><line x1="3" y1="6" x2="3.01" y2="6"/><line x1="3" y1="12" x2="3.01" y2="12"/><line x1="3" y1="18" x2="3.01" y2="18"/></svg>',
    "history": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#787b86" stroke-width="2"><circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/></svg>',
    "insight": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#787b86" stroke-width="2"><path d="M12 2L2 7l10 5 10-5-10-5z"/><path d="M2 17l10 5 10-5"/></svg>',
    "play": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#26a69a" stroke-width="2"><polygon points="5 3 19 12 5 21 5 3"/></svg>',
    "pause": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#787b86" stroke-width="2"><rect x="6" y="4" width="4" height="16"/><rect x="14" y="4" width="4" height="16"/></svg>',
    "refresh": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#787b86" stroke-width="2"><path d="M23 4v6h-6"/><path d="M1 20v-6h6"/><path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15"/></svg>',
    "exec": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#2962ff" stroke-width="2"><polygon points="5 3 19 12 5 21 5 3"/></svg>',
}


def _icon(name: str, color: str | None = None) -> str:
    """Retorna HTML com ícone inline. Use em st.markdown(..., unsafe_allow_html=True)."""
    svg = _ICONS.get(name, "")
    if color and "stroke=" in svg:
        svg = svg.replace('stroke="#787b86"', f'stroke="{color}"')
        svg = svg.replace('stroke="#26a69a"', f'stroke="{color}"')
        svg = svg.replace('stroke="#2962ff"', f'stroke="{color}"')
    return f'<span style="display:inline-flex;align-items:center;gap:6px;vertical-align:middle">{svg}</span>'


def _parse_quote_result(r: dict, ticker: str) -> dict:
    """Extrai name e logo de um resultado da Brapi."""
    name = r.get("longName") or r.get("shortName") or r.get("symbol", ticker)
    logo = r.get("logourl") or r.get("logo", "")
    return {"name": name, "logo": logo}


def get_ticker_info(tickers: list[str], token: str) -> dict[str, dict]:
    """Retorna {ticker: {name, logo}} para exibição. Usa Brapi.
    A API falha ao misturar BR e US, e em lotes grandes — buscamos
    por mercado e em lotes pequenos, com fallback individual."""
    if not token or not tickers:
        return {}
    info = {}
    br_tickers = [t for t in tickers if t.upper().endswith(".SA")]
    us_tickers = [t for t in tickers if not t.upper().endswith(".SA")]

    def fetch_batch(chunk: list[str], is_br: bool) -> None:
        results = get_quotes(chunk, token, range_period="1d")
        if results:
            for r in results:
                sym = r.get("symbol", "")
                orig = next(
                    (t for t in chunk if t.replace(".SA", "") == sym or t == sym),
                    chunk[0] if chunk else sym,
                )
                info[orig] = _parse_quote_result(r, orig)
        else:
            for t in chunk:
                single = get_quotes([t], token, range_period="1d")
                if single:
                    info[t] = _parse_quote_result(single[0], t)

    # Brasil: lote de 8 (Brapi é instável com muitos)
    for i in range(0, len(br_tickers), 8):
        fetch_batch(br_tickers[i : i + 8], is_br=True)

    # EUA: sempre individual (Brapi falha com múltiplos US)
    for t in us_tickers:
        single = get_quotes([t], token, range_period="1d")
        if single:
            info[t] = _parse_quote_result(single[0], t)

    return info


PROJECT_ROOT = Path(__file__).parent
DATA_DIR = PROJECT_ROOT / "data"


def load_config() -> dict:
    with (PROJECT_ROOT / "config.yaml").open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_trades() -> pd.DataFrame:
    path = DATA_DIR / "trades.csv"
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path)


def load_explanations() -> list:
    path = DATA_DIR / "explanations_log.json"
    if not path.exists():
        return []
    import json
    with path.open("r", encoding="utf-8") as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            return []


def load_equity_from_backtest() -> list[float]:
    """Tenta carregar curva de capital de execução anterior (simulação)."""
    path = DATA_DIR / "equity_curve.json"
    if not path.exists():
        return []
    import json
    with path.open("r", encoding="utf-8") as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            return []


def page_como_funciona():
    """Página didática explicando como o robô funciona."""
    st.markdown(f"## {_icon('robot')} Como funciona o seu Robô de Trading", unsafe_allow_html=True)
    st.markdown("""
    Entenda em poucos passos o que o robô faz — **antes de conectar com a XP**.
    Tudo aqui é **simulado** com dados reais do mercado.
    """)

    st.markdown("---")
    st.markdown("### 1. De onde vêm os dados?")
    st.markdown("""
    O robô usa **preços reais** das ações listadas no seu `config.yaml`:
    - **Brasil (B3):** PETR4, VALE3, ITUB4, etc. — via Brapi ou Yahoo Finance
    - **EUA:** AAPL, MSFT, NVDA, etc.
    - **Período:** últimos 30 ou 60 dias de pregões reais
    """)
    config = load_config()
    token = os.environ.get("BRAPI_TOKEN") or (config.get("dashboard", {}) or {}).get("brapi_token", "")
    if token:
        st.success("Token Brapi configurado — usando dados em tempo real do mercado.")
    else:
        st.info("Configure o token Brapi em Configurações para usar dados oficiais. Sem token, usamos Yahoo Finance.")

    st.markdown("---")
    st.markdown("### 2. O que o robô faz a cada dia?")
    st.markdown("""
    Para **cada dia** da simulação (em ordem cronológica):

    | Etapa | O que acontece |
    |------|----------------|
    | **Análise** | O robô calcula indicadores: médias móveis (9, 21, 50), RSI, bandas de Bollinger, MACD |
    | **Sinais** | 3 estratégias avaliam: Momentum (tendência), Reversão à Média (extremos), Híbrida |
    | **Decisão** | Se um sinal diz "comprar" e há dinheiro disponível → abre posição com stop-loss e take-profit |
    | **Gestão** | Fecha posições que atingiram stop ou alvo; respeita limite de perda diária |
    """)

    st.markdown("---")
    st.markdown("### 3. Passo a passo para operar")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("""
        **No menu lateral:**
        1. Configure **Conta XP** em Configurações (login, servidor, marque "Usar conta XP")
        2. Abra o **MetaTrader 5** e faça login na conta XP
        3. Clique em **Rodar ao vivo (conta XP)** para executar
        """)
    with col2:
        st.markdown("""
        **O que você verá:**
        - **Dashboard:** patrimônio, P&L, decisões
        - **Robô ao vivo:** ordens enviadas para sua conta
        - **Histórico:** todos os trades realizados
        """)

    st.markdown("---")
    st.markdown("### 4. Onde estão os resultados?")
    st.markdown("""
    - `data/trades.csv` — cada trade (compra/venda) com P&L
    - `data/equity_curve.json` — evolução do patrimônio
    """)


def page_inicio():
    """Página inicial com guia passo a passo."""
    st.markdown(f"## {_icon('chart')} Bem-vindo ao Robô de Trading", unsafe_allow_html=True)
    st.markdown("""
    Este painel opera em **modo real** via conta XP (MetaTrader 5).
    Configure sua conta em Configurações e execute **Rodar ao vivo**.
    """)
    trades = load_trades()
    equity = load_equity_from_backtest()
    config = load_config()
    conta_ok = config.get("executor", {}).get("type") == "mt5" and config.get("mt5", {}).get("enabled")
    tem_dados = not trades.empty or (equity and len(equity) > 1)

    st.markdown("### O que fazer agora?", unsafe_allow_html=True)
    passo = 1
    if not conta_ok:
        st.warning(f"**Passo {passo}**: Configure **Conta XP** em Configurações: número da conta, servidor e marque \"Usar conta XP\". Salve.")
        passo += 1
    st.success(f"**Passo {passo}**: Abra o **MetaTrader 5** e faça login na conta XP.")
    passo += 1
    st.success(f"**Passo {passo}**: Clique em **Rodar ao vivo (conta XP)** na barra lateral para executar.")
    passo += 1
    st.success(f"**Passo {passo}**: Confira **Estratégias** e **Histórico de Aprendizados** para entender os padrões.")
    passo += 1
    st.info(f"**Dica:** Antes de alterar parâmetros em **Configurações**, leia o **Tutorial** para entender limites, perdas, ganhos e demais opções de risco.")

    st.divider()
    st.markdown(f"### {_icon('analytics')} Resumo rápido", unsafe_allow_html=True)
    col1, col2, col3 = st.columns(3)
    with col1:
        capital = load_config().get("general", {}).get("initial_capital", 100_000)
        eq_final = equity[-1] if equity else capital
        st.metric("Seu patrimônio", f"R$ {float(eq_final):,.2f}", help="Valor da carteira")
    with col2:
        n_trades = len(trades) if not trades.empty else 0
        st.metric("Trades realizados", n_trades, help="Quantidade de operações que o robô executou")
    with col3:
        st.metric("Status", "Pronto" if (conta_ok or tem_dados) else "Configure conta XP", help="Configure conta XP e rode ao vivo")


def page_dashboard():
    """Dashboard gráfico estilo TradeBot: portfólio, estratégias, ativos e decisões."""
    config = load_config()
    capital = float(config.get("general", {}).get("initial_capital", 50_000))
    equity = load_equity_from_backtest()
    trades = load_trades()
    events = load_simulation_events()
    token = os.environ.get("BRAPI_TOKEN") or config.get("dashboard", {}).get("brapi_token") or ""
    strat_cfg = config.get("strategies", {})

    # Header
    col_head1, col_head2 = st.columns([3, 1])
    with col_head1:
        badge = "CONTA REAL" if (config.get("executor", {}).get("type") == "mt5" and config.get("mt5", {}).get("enabled")) else "CONFIGURE CONTA XP"
        st.markdown(f'<span class="tradebot-badge">{badge}</span>', unsafe_allow_html=True)
    with col_head2:
        st.markdown('<span class="tradebot-status-live">Última atualização: agora</span>', unsafe_allow_html=True)

    st.markdown("---")

    # --- Visão geral do portfólio (4 cards) ---
    eq_val = equity[-1] if equity else capital
    ret_pct = ((eq_val / capital) - 1) * 100 if capital > 0 else 0
    n_posicoes = 0
    if events:
        last_ev = events[-1]
        n_posicoes = len(last_ev.get("positions", []))
    pnl_hoje = 0.0
    if equity and len(equity) > 1:
        pnl_hoje = equity[-1] - equity[-2] if len(equity) >= 2 else 0
    pnl_hoje_pct = (pnl_hoje / equity[-2] * 100) if equity and len(equity) >= 2 and equity[-2] else 0

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(f"""
        <div class="tradebot-card">
            <div class="tradebot-card-value">R$ {float(eq_val):,.2f}</div>
            <div class="tradebot-card-label">Patrimônio Total</div>
            <div class="tradebot-card-label">Capital inicial: R$ {capital:,.0f}</div>
        </div>
        """, unsafe_allow_html=True)
    with c2:
        ret_class = "tradebot-var-pos" if ret_pct >= 0 else "tradebot-var-neg"
        st.markdown(f"""
        <div class="tradebot-card">
            <div class="tradebot-card-value {ret_class}">R$ {float(eq_val - capital):+,.2f}</div>
            <div class="tradebot-card-label">Lucro/Prejuízo Total</div>
            <div class="tradebot-card-label {ret_class}">{ret_pct:+.2f}%</div>
        </div>
        """, unsafe_allow_html=True)
    with c3:
        pnl_class = "tradebot-var-pos" if pnl_hoje >= 0 else "tradebot-var-neg"
        st.markdown(f"""
        <div class="tradebot-card">
            <div class="tradebot-card-value {pnl_class}">R$ {float(pnl_hoje):+,.2f}</div>
            <div class="tradebot-card-label">P&L Hoje</div>
            <div class="tradebot-card-label {pnl_class}">{pnl_hoje_pct:+.2f}%</div>
        </div>
        """, unsafe_allow_html=True)
    with c4:
        st.markdown(f"""
        <div class="tradebot-card">
            <div class="tradebot-card-value">{n_posicoes}</div>
            <div class="tradebot-card-label">Posições Abertas</div>
            <div class="tradebot-card-label">ativos em carteira</div>
        </div>
        """, unsafe_allow_html=True)

    # --- Estratégias ativas (3 cards com mini gráficos) ---
    st.subheader("Estratégias Ativas")
    strat_info = {
        "momentum": ("Momentum Trend", "Cruzamento de médias móveis (9 vs 21 períodos) com confirmação de RSI e MACD.", bool(strat_cfg.get("momentum", {}).get("enabled", True))),
        "mean_reversion": ("Reversão à Média", "Bandas de Bollinger + RSI em níveis extremos (abaixo de 30 ou acima de 70).", bool(strat_cfg.get("mean_reversion", {}).get("enabled", True))),
        "hybrid": ("Breakout de Volatilidade", "Rompimento de canais de preço com confirmação de volume acima da média.", bool(strat_cfg.get("hybrid", {}).get("enabled", True))),
    }
    strat_cols = st.columns(3)
    for idx, (key, (nome, desc, enabled)) in enumerate(strat_info.items()):
        with strat_cols[idx]:
            df = trades
            strat_trades = df[df["strategy"] == key] if not df.empty and "strategy" in df.columns else pd.DataFrame()
            n_trades = len(strat_trades)
            pnl_strat = strat_trades["pnl_pct"].sum() if not strat_trades.empty and "pnl_pct" in strat_trades.columns else 0
            win_rate = (strat_trades["pnl_pct"] > 0).mean() * 100 if not strat_trades.empty and "pnl_pct" in strat_trades.columns else 0
            eq_hist = equity if equity else [capital]
            mini_data = eq_hist[-min(30, len(eq_hist)):] if eq_hist else [0]
            fig = go.Figure(data=go.Scatter(y=mini_data, mode="lines", line=dict(color="#26a69a" if pnl_strat >= 0 else "#ef5350", width=2)))
            fig.update_layout(
                margin=dict(l=0, r=0, t=0, b=0),
                height=60,
                xaxis=dict(visible=False),
                yaxis=dict(visible=False),
                template="plotly_dark",
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
            )
            st.markdown(f"**{nome}**")
            status = f"{_icon('play')} Rodando" if enabled else f"{_icon('pause')} Pausado"
            st.markdown(f'<div style="font-size:0.9rem;color:#d1d4dc">{status}</div>', unsafe_allow_html=True)
            st.caption(desc[:80] + "..." if len(desc) > 80 else desc)
            pnl_class = "tradebot-var-pos" if pnl_strat >= 0 else "tradebot-var-neg"
            st.markdown(f'<span class="{pnl_class}">{pnl_strat:+.2f}%</span> retorno', unsafe_allow_html=True)
            st.caption(f"{n_trades} trades · Win rate: {win_rate:.1f}%")
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key=f"strat_mini_{key}")

    # --- Monitoramento de ativos + Feed de decisões ---
    col_ativos, col_feed = st.columns([1, 1])

    with col_ativos:
        st.markdown("### Brasil (B3)", unsafe_allow_html=True)
        br_tickers = list(config.get("assets", {}).get("asset_groups", {}).get("br_melhores", {}).get("tickers_enabled", {}).keys())[:10]
        if not br_tickers:
            br_tickers = ["PETR4.SA", "VALE3.SA", "ITUB4.SA", "BBDC4.SA", "B3SA3.SA"]
        if token and br_tickers:
            infos = get_ticker_info(br_tickers[:6], token)
            quotes = {}
            for t in br_tickers[:6]:
                res = get_quotes([t], token, range_period="1d")
                if res:
                    quotes[t] = res[0]
            for t in br_tickers[:6]:
                q = quotes.get(t, {})
                info = infos.get(t, {})
                logo = info.get("logo", "")
                close = float(q.get("regularMarketPrice") or q.get("close") or 0)
                chg = float(q.get("regularMarketChangePercent") or q.get("changePercent") or 0)
                chg_cls = "tradebot-var-pos" if chg >= 0 else "tradebot-var-neg"
                logo_html = f'<img src="{logo}" class="tradebot-asset-logo" alt=""/>' if logo else '<span style="width:32px;height:32px;display:inline-block;background:#2a2e39;border-radius:6px;text-align:center;line-height:32px;font-size:12px;color:#b2b5be;">' + t.replace(".SA","")[:2] + "</span>"
                st.markdown(f"""
                <div class="tradebot-asset-row">
                    {logo_html}
                    <div>
                        <div class="tradebot-asset-ticker">{t.replace(".SA","")}</div>
                        <div class="tradebot-asset-price">R$ {close:,.2f} <span class="{chg_cls}">{chg:+.2f}%</span></div>
                    </div>
                </div>
                """, unsafe_allow_html=True)
        else:
            st.caption("Configure o token Brapi em Configurações para ver ativos.")
        st.divider()
        st.markdown("### USA", unsafe_allow_html=True)
        us_tickers = list(config.get("assets", {}).get("asset_groups", {}).get("usa_melhores", {}).get("tickers_enabled", {}).keys())[:6]
        if not us_tickers:
            us_tickers = ["AAPL", "MSFT", "NVDA", "GOOGL"]
        if token and us_tickers:
            infos_us = get_ticker_info(us_tickers[:4], token)
            for t in us_tickers[:4]:
                res = get_quotes([t], token, range_period="1d")
                if res:
                    q = res[0]
                    info = infos_us.get(t, {})
                    logo = info.get("logo", "")
                    close = float(q.get("regularMarketPrice") or q.get("close") or 0)
                    chg = float(q.get("regularMarketChangePercent") or q.get("changePercent") or 0)
                    chg_cls = "tradebot-var-pos" if chg >= 0 else "tradebot-var-neg"
                    logo_html = f'<img src="{logo}" class="tradebot-asset-logo" alt=""/>' if logo else f'<span style="width:32px;height:32px;display:inline-block;background:#2a2e39;border-radius:6px;text-align:center;line-height:32px;font-size:12px;color:#b2b5be;">{t[:2]}</span>'
                    st.markdown(f"""
                    <div class="tradebot-asset-row">
                        {logo_html}
                        <div>
                            <div class="tradebot-asset-ticker">{t}</div>
                            <div class="tradebot-asset-price">${close:,.2f} <span class="{chg_cls}">{chg:+.2f}%</span></div>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
        else:
            st.caption("Configure o token Brapi.")

    with col_feed:
        st.subheader("Feed de Decisões do Robô")
        st.markdown('<span class="tradebot-status-live">AO VIVO</span>', unsafe_allow_html=True)
        decisions = []
        for ev in reversed(events[-20:]) if events else []:
            for o in ev.get("orders", []):
                decisions.append({"action": "buy", "ticker": o.get("ticker", ""), "reason": o.get("reason", ""), "price": o.get("price"), "qty": o.get("qty"), "date": ev.get("date", "")})
            for c in ev.get("closed", []):
                decisions.append({"action": "sell", "ticker": c.get("ticker", ""), "reason": c.get("reason", ""), "pnl": c.get("pnl_pct"), "date": ev.get("date", "")})
        if not decisions:
            decisions = []
            if not trades.empty and len(trades) > 0:
                for _, row in trades.tail(10).iterrows():
                    ticker = row.get("ticker", "")
                    pnl = row.get("pnl_pct", 0)
                    decisions.append({"action": "sell", "ticker": ticker, "reason": "Trade fechado", "pnl": pnl, "date": ""})
        for d in decisions[-8:]:
            act = d.get("action", "")
            cls = "tradebot-decision-buy" if act == "buy" else "tradebot-decision-sell"
            lbl = "COMPRA" if act == "buy" else "VENDA"
            ticker = d.get("ticker", "")
            reason = d.get("reason", "")
            extra = f" Preço: R$ {d.get('price', 0):.2f} Qtd: {d.get('qty', 0)}" if act == "buy" else f" P&L: {d.get('pnl', 0):+.2f}%"
            st.markdown(f"""
            <div class="tradebot-decision {cls}">
                <div class="tradebot-decision-ticker">{ticker} — {lbl}</div>
                <div class="tradebot-decision-reason">{reason}{extra}</div>
            </div>
            """, unsafe_allow_html=True)
        if not decisions:
            st.caption("Execute uma simulação para ver as decisões do robô.")


def page_visao_geral():
    st.markdown(f"## {_icon('chart')} Visão Geral — Seu painel principal", unsafe_allow_html=True)
    config = load_config()
    capital = float(config.get("general", {}).get("initial_capital", 100_000))
    equity = load_equity_from_backtest()
    trades = load_trades()
    token = os.environ.get("BRAPI_TOKEN") or config.get("dashboard", {}).get("brapi_token") or ""
    risk_cfg = config.get("risk", {})

    # Cards principais
    st.subheader("Indicadores")
    n_cols = 6 if token else 5
    cols = st.columns(n_cols)
    idx = 0
    if token:
        ibov = get_index_quote(token)
        if ibov:
            with cols[idx]:
                close_num = float(ibov.get("regularMarketPrice") or ibov.get("close") or 0)
                pct_num = ibov.get("regularMarketChangePercent") or ibov.get("changePercent")
                try:
                    delta = f"{float(pct_num):.2f}%" if pct_num is not None else ""
                except (TypeError, ValueError):
                    delta = ""
                st.metric("Ibovespa", f"{close_num:,.0f}", delta)
                st.caption("Mercado brasileiro ao vivo")
            idx += 1
    with cols[idx]:
        eq_val = equity[-1] if equity else capital
        ret = ((eq_val / capital) - 1) * 100 if capital > 0 else 0
        st.metric("Patrimônio", f"R$ {float(eq_val):,.2f}", f"{ret:+.1f}%")
        st.caption("Resultado das operações")
    idx += 1
    with cols[idx]:
        st.metric("Trades", str(len(trades)) if not trades.empty else "0", "")
        st.caption("Operações realizadas")
    idx += 1
    with cols[idx]:
        meta_pct = config.get("general", {}).get("meta_semanal_pct", 0.10) * 100
        st.metric("Meta semanal", f"{meta_pct:.0f}%", help="Objetivo de ganho semanal")
    idx += 1
    with cols[idx]:
        st.metric("Perda diária máx.", f"{risk_cfg.get('daily_loss_limit_pct', 0.03)*100:.1f}%", help="Limite de proteção")
    idx += 1
    with cols[idx]:
        st.metric("Drawdown máx.", f"{risk_cfg.get('max_drawdown_pct', 0.15)*100:.1f}%", help="Máxima queda permitida")

    # Curva de capital
    st.subheader("Curva de capital")
    if equity and len(equity) > 1:
        df = pd.DataFrame({"Patrimônio (R$)": equity, "Dia": range(len(equity))})
        fig = go.Figure(data=go.Scatter(x=df["Dia"], y=df["Patrimônio (R$)"], mode="lines", line=dict(color="#26a69a", width=3), fill="tozeroy"))
        fig.update_layout(
            title="Evolução do patrimônio ao longo dos dias",
            xaxis_title="Dia da simulação",
            yaxis_title="Patrimônio (R$)",
            template="plotly_dark",
            paper_bgcolor="#131722",
            plot_bgcolor="#1e222d",
            font={"color": "#e2e8f0"},
            height=350,
        )
        st.plotly_chart(fig, use_container_width=True)
        st.caption("**Como interpretar**: Linha subindo = robô ganhou; linha caindo = prejuízos. Busque curvas estáveis com tendência de alta.")
    else:
        st.info("Execute um backtest ou simulação (barra lateral) para ver sua curva de capital aqui.")


def page_operacoes():
    st.markdown(f"## {_icon('list')} Operações em Andamento", unsafe_allow_html=True)
    st.markdown("Posições que o robô tem abertas **durante** a simulação (em cada dia).")
    events = load_simulation_events()
    if events:
        ev = events[-1]
        pos = ev.get("positions", [])
        if pos:
            st.subheader("Última posição ao fim da simulação")
            st.dataframe(pd.DataFrame(pos), use_container_width=True)
        else:
            st.info("Ao final da última simulação, o robô não tinha posições abertas (todas foram fechadas por stop ou take-profit).")
    else:
        st.info("Execute uma simulação para ver as posições que o robô manteve ao longo do tempo. Vá em **Robô ao vivo** e navegue pelos dias.")


def page_historico():
    st.markdown(f"## {_icon('history')} Histórico de Trades", unsafe_allow_html=True)
    st.markdown("Todas as operações que o robô executou — compras e vendas com seus resultados.")
    df = load_trades()
    if df.empty:
        st.info("Nenhum trade ainda. Execute **Rodar backtest** ou **Rodar simulação** na barra lateral.")
        return
    st.subheader("Resumo")
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Total de trades", len(df))
    with col2:
        if "pnl_pct" in df.columns:
            wins = (df["pnl_pct"] > 0).sum()
            st.metric("Operações lucrativas", f"{wins} ({100*wins/len(df):.0f}%)")
    with col3:
        if "pnl_pct" in df.columns:
            st.metric("P&L médio", f"{df['pnl_pct'].mean():+.2f}%")
    if "pnl_pct" in df.columns:
        st.subheader("Distribuição dos retornos")
        fig = go.Figure(data=[go.Histogram(x=df["pnl_pct"], nbinsx=15, marker_color="#2962ff")])
        fig.update_layout(
            title="Quantos trades tiveram cada faixa de retorno?",
            xaxis_title="Retorno (%)",
            yaxis_title="Quantidade",
            template="plotly_dark",
            paper_bgcolor="#131722",
            plot_bgcolor="#1e222d",
            font={"color": "#e2e8f0"},
            height=280,
        )
        st.plotly_chart(fig, use_container_width=True)
    st.subheader("Tabela completa")
    st.dataframe(df, use_container_width=True, height=300)


def load_simulation_events() -> list:
    """Carrega eventos da última simulação para replay."""
    path = DATA_DIR / "simulation_events.json"
    if not path.exists():
        return []
    import json
    with path.open("r", encoding="utf-8") as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            return []


def run_live_from_dashboard():
    """Executa robô em modo real (MT5) ou paper e retorna resultado."""
    from trading_engine import run_live
    config = load_config()
    return run_live(config=config)


def page_robo_ao_vivo():
    st.markdown(f"## {_icon('robot')} Robô ao vivo", unsafe_allow_html=True)
    config = load_config()
    usar_mt5 = config.get("executor", {}).get("type") == "mt5" and config.get("mt5", {}).get("enabled")

    with st.expander("Verificar conexões (Brapi + conta XP/MT5)", expanded=True):
        if st.button("Testar conexões agora", key="verify_conn"):
            from verify_connections import verify_brapi, verify_mt5
            token = config.get("dashboard", {}).get("brapi_token") or ""
            brapi = verify_brapi(token)
            mt5_cfg = config.get("mt5", {})
            mt5_result = verify_mt5(mt5_cfg.get("login"), mt5_cfg.get("server")) if usar_mt5 else {"ok": False, "message": "Configure conta XP em Configurações", "details": {}}
            st.session_state["_verify_brapi"] = brapi
            st.session_state["_verify_mt5"] = mt5_result
            st.rerun()
        if "_verify_brapi" in st.session_state:
            brapi = st.session_state["_verify_brapi"]
            mt5_result = st.session_state.get("_verify_mt5", {})
            col1, col2 = st.columns(2)
            with col1:
                (st.success if brapi["ok"] else st.error)(f"**Brapi (dados de mercado):** {brapi['message']}")
            with col2:
                (st.success if mt5_result.get("ok") else st.warning)(f"**MT5 (conta XP):** {mt5_result.get('message', '-')}")
            if not brapi["ok"]:
                st.caption("Sem Brapi funcionando, o robô não consegue obter preços. Configure o token em Configurações → API Brapi.")

    st.markdown("**Executar ao vivo** — Ordens reais via conta XP (MetaTrader 5).")
    if not usar_mt5:
        st.error("Configure conta XP em **Configurações**: marque \"Usar conta XP\" e clique em **Ativar conta XP**. Modo simulação foi desativado.")

    if st.button("Rodar ao vivo agora", type="primary", use_container_width=True, disabled=not usar_mt5):
        with st.spinner("Executando robô ao vivo..."):
            result = run_live_from_dashboard()
        if "error" in result:
            st.error(result["error"])
        else:
            st.success("Concluído!")
            st.metric("Patrimônio", f"R$ {result.get('equity', 0):,.2f}")
            for o in result.get("orders_placed", []):
                st.info(f"Ordem: {o['side']} {o['qty']} {o['ticker']} @ R$ {o['price']:.2f}")
            for c in result.get("closed", []):
                pnl = c.get("pnl_pct", 0)
                (st.success if pnl > 0 else st.error)(f"Fechado {c['ticker']} ({c.get('reason', '')}): {pnl:+.2f}%")
            st.rerun()

    st.divider()
    events = load_simulation_events()
    if not events:
        st.info("Execute **Rodar ao vivo** para operar. Resultados aparecerão em Dashboard e Histórico de Trades.")
        return
    total = len(events)
    max_dia = max(0, total - 1)
    dia_init = min(st.session_state.get("_live_dia", 0), max_dia)
    dia = st.slider("Dia da simulação", 0, max_dia, dia_init, key="live_dia")
    st.caption(f"Dia {dia + 1} de {total}")
    st.session_state["_live_dia"] = dia
    auto = st.checkbox("Avançar automaticamente (a cada 2 seg)", value=False, key="live_auto")
    if auto and dia < total - 1:
        import time
        time.sleep(2)
        st.session_state["_live_dia"] = dia + 1
        st.rerun()
    ev = events[dia] if 0 <= dia < total else {}
    col1, col2 = st.columns(2)
    with col1:
        st.metric("Data", ev.get("date", "-"))
        eq_val = ev.get("equity", 0) or 0
        st.metric("Patrimônio", f"R$ {float(eq_val):,.2f}")
    with col2:
        pos = ev.get("positions", [])
        st.metric("Posições abertas", len(pos))
        if ev.get("blocked"):
            st.warning(ev["blocked"])
    if pos:
        st.subheader("Posições abertas")
        st.dataframe(pd.DataFrame(pos), use_container_width=True)
    if ev.get("orders"):
        st.subheader("Ordens executadas neste dia")
        for o in ev["orders"]:
            st.success(f"**Compra {o['ticker']}**: {o['qty']} ações a R$ {o['price']:.2f} — {o.get('reason', '')[:80]}")
    if ev.get("closed"):
        st.subheader("Posições fechadas")
        for c in ev["closed"]:
            pnl = c.get("pnl_pct", 0)
            txt = f"**{c['ticker']}** {c.get('reason', '')} — P&L: {pnl:+.2f}%"
            (st.success(txt) if pnl > 0 else st.error(txt))
    if ev.get("signals"):
        with st.expander("Sinais analisados"):
            for s in ev["signals"][:10]:
                st.caption(f"{s.get('ticker')} ({s.get('action')}): {s.get('explanation', '')[:100]}")
    if dia > 0:
        equity_hist = [float(events[i].get("equity", 0) or 0) for i in range(dia + 1)]
        fig = go.Figure(data=go.Scatter(y=equity_hist, mode="lines", line=dict(color="#26a69a", width=2)))
        fig.update_layout(
            title="Curva de capital até este dia",
            template="plotly_dark",
            paper_bgcolor="#131722",
            plot_bgcolor="#1e222d",
            font={"color": "#e2e8f0"},
            height=200,
        )
        st.plotly_chart(fig, use_container_width=True)


def page_melhores_acoes():
    st.markdown(f"## {_icon('analytics')} Melhores Ações do Dia", unsafe_allow_html=True)
    config = load_config()
    token = os.environ.get("BRAPI_TOKEN") or config.get("dashboard", {}).get("brapi_token") or ""

    if not token:
        st.warning("Configure o token Brapi em Configurações para ver cotações em tempo real.")
        return

    # Opções de ordenação
    sort_by = st.selectbox(
        "Ordenar por",
        ["volume", "change", "change_abs", "close", "market_cap_basic", "name"],
        format_func=lambda x: {"volume": "Volume", "change": "Variação %", "change_abs": "Variação R$", "close": "Preço", "market_cap_basic": "Valor de mercado", "name": "Nome"}[x],
        key="melhores_sort",
    )
    limit = st.slider("Quantidade de ativos", 5, 50, 15, key="melhores_limit")

    # Ibovespa — buscado separadamente (quote/list não retorna preço dos índices)
    ibov = get_index_quote(token)
    if ibov:
        close_ibov = float(ibov.get("regularMarketPrice") or ibov.get("close") or 0)
        chg_ibov = ibov.get("regularMarketChangePercent") or ibov.get("changePercent")
        chg_ibov_val = float(chg_ibov) if chg_ibov is not None else 0
        if close_ibov > 0:
            col_ibov1, col_ibov2, col_ibov3 = st.columns(3)
            with col_ibov1:
                st.metric("Ibovespa", f"{close_ibov:,.0f}", f"{chg_ibov_val:+.2f}%")
            st.divider()

    data = get_quote_list(token, sort_by=sort_by, sort_order="desc", limit=limit)
    stocks = data.get("stocks", [])
    indexes = data.get("indexes", [])

    # Índices com preço válido (quote/list pode retornar sem close para alguns)
    valid_indexes = [i for i in (indexes or []) if float(i.get("close") or i.get("regularMarketPrice") or 0) > 0]
    if valid_indexes:
        with st.expander("Outros índices", expanded=False):
            for idx in valid_indexes[:5]:
                ticker = idx.get("stock", "")
                name = idx.get("name", "")
                close_val = float(idx.get("close") or idx.get("regularMarketPrice") or 0)
                chg_val = float(idx.get("change") or idx.get("regularMarketChangePercent") or 0)
                st.metric(f"{ticker} - {name}", f"R$ {close_val:,.2f}", f"{chg_val:+.2f}%")

    # Filtrar ações com preço válido (evitar R$ 0,00)
    stocks = [s for s in stocks if float(s.get("close") or s.get("regularMarketPrice") or 0) > 0]

    if stocks:
        st.subheader("Ranking B3 (tempo real)")
        df = pd.DataFrame(stocks)
        df = df.rename(columns={"stock": "Ticker", "name": "Nome", "close": "Preço", "change": "Var %", "volume": "Volume", "sector": "Setor", "market_cap": "Val. Mercado"})
        cols_show = ["Ticker", "Nome", "Preço", "Var %", "Volume", "Setor"]
        cols_show = [c for c in cols_show if c in df.columns]
        df_display = df[cols_show].copy()
        if "Var %" in df_display.columns:
            df_display["Var %"] = df_display["Var %"].apply(lambda x: f"{float(x):+.2f}%" if pd.notna(x) else "N/D")
        if "Preço" in df_display.columns:
            df_display["Preço"] = df_display["Preço"].apply(lambda x: f"R$ {float(x):,.2f}" if pd.notna(x) and float(x) > 0 else "N/D")
        if "Volume" in df_display.columns:
            df_display["Volume"] = df_display["Volume"].apply(lambda x: f"{int(x):,.0f}" if pd.notna(x) else "N/D")
        st.dataframe(df_display, use_container_width=True, height=400)

        # Top 3 destaque (apenas com preço válido)
        st.subheader("Top 3 do dia (maior volume)")
        for i, row in enumerate(stocks[:3], 1):
            ticker = row.get("stock", "")
            name = row.get("name", "")
            close = row.get("close", 0)
            chg = row.get("change", 0)
            vol = row.get("volume", 0)
            logo = row.get("logo", "")
            with st.container():
                c1, c2 = st.columns([1, 4])
                with c1:
                    if logo:
                        st.markdown(
                            f'<img src="{logo}" width="48" height="48" style="object-fit:contain"/>',
                            unsafe_allow_html=True,
                        )
                with c2:
                    chg_val = float(chg or 0)
                    chg_fmt = f"{chg_val:+.2f}%" if abs(chg_val) < 100 else f"{chg_val:+.2f}"
                    close_val = float(row.get("close", 0) or 0)
                    st.metric(f"#{i} {ticker} - {name}", f"R$ {close_val:,.2f}", chg_fmt)
                    st.caption(f"Volume: {float(vol or 0):,.0f}")
    else:
        st.info("Nenhum ativo com cotação válida no momento. Verifique o token Brapi ou tente novamente em instantes.")


def page_aprendizado():
    st.markdown(f"## {_icon('insight')} Aprendizado e Insights", unsafe_allow_html=True)
    st.markdown("Aqui o robô mostra **o que aprendeu** com os trades e **dicas** para sua análise.")
    df = load_trades()
    explanations = load_explanations()

    # Conteúdo educativo (sempre visível)
    with st.expander("Entenda como o robô aprende", expanded=True):
        st.markdown("""
        **O que o robô faz com memória:**
        - Guarda cada trade: ativo, estratégia, indicadores no momento da compra e o resultado (lucro/prejuízo)
        - Re-treina modelos periódicamente para identificar **quais condições** geram melhores resultados
        - Ajusta filtros: por exemplo, evita horários ou ativos que vêm dando prejuízo
        - **Você pode usar**: confira abaixo as estratégias que mais performam e padrões a evitar
        """)

    # Insights com dados
    if not df.empty:
        st.markdown(f"### {_icon('analytics')} Sua performance por estratégia", unsafe_allow_html=True)
        if "strategy" in df.columns:
            strat_counts = df["strategy"].dropna().value_counts()
            if not strat_counts.empty:
                fig = go.Figure(data=[go.Bar(x=strat_counts.index.astype(str), y=strat_counts.values, marker_color="#2962ff")])
                fig.update_layout(
                    title="Quantidade de trades por estratégia",
                    xaxis_title="Estratégia",
                    yaxis_title="Trades",
                    template="plotly_dark",
                    paper_bgcolor="#131722",
                    plot_bgcolor="#1e222d",
                    font={"color": "#e2e8f0"},
                    height=250,
                )
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.caption("Dados de estratégia ainda não disponíveis.")
        if "pnl_pct" in df.columns and "strategy" in df.columns:
            st.subheader("Retorno médio por estratégia")
            avg_pnl = df.groupby("strategy")["pnl_pct"].mean().dropna()
            if not avg_pnl.empty:
                cores = ["#26a69a" if v > 0 else "#ef5350" for v in avg_pnl.values]
                fig2 = go.Figure(data=[go.Bar(x=avg_pnl.index.astype(str), y=avg_pnl.values, marker_color=cores)])
                fig2.update_layout(
                    title="P&L médio (%) por estratégia — verde = lucro, vermelho = prejuízo",
                    xaxis_title="Estratégia",
                    yaxis_title="Retorno médio %",
                    template="plotly_dark",
                    paper_bgcolor="#131722",
                    plot_bgcolor="#1e222d",
                    font={"color": "#e2e8f0"},
                    height=250,
                )
                st.plotly_chart(fig2, use_container_width=True)
        st.markdown(f"### {_icon('list')} Últimos trades", unsafe_allow_html=True)
        st.dataframe(df.tail(10), use_container_width=True)
    else:
        st.info("""
        **Ainda não há trades.** Execute uma simulação (barra lateral) para o robô começar a aprender.
        Assim que houver operações, aqui aparecerão:
        - Gráfico de trades por estratégia
        - Retorno médio por estratégia (qual performa melhor)
        - Padrões que o robô está evitando
        """)

    # Últimas explicações (modo explicar)
    if explanations:
        st.subheader("Últimas decisões do robô (com justificativa)")
        for ex in explanations[-5:][::-1]:
            exp = ex.get("explanation", "") or ""
            exp_short = exp[:120] + "..." if len(exp) > 120 else exp
            st.markdown(f"- **{ex.get('ticker', '')}** ({ex.get('action', '')}): {exp_short}")


def page_tutorial():
    """Menu de tutorial explicando todas as configurações e seus impactos."""
    st.markdown(f"## {_icon('insight')} Tutorial — Guia Completo de Configurações", unsafe_allow_html=True)
    st.markdown("""
    Entenda cada parâmetro do robô e **como ele impacta** suas operações.
    Este guia cobre principalmente **limites, perdas, ganhos e risco**.
    """)
    st.divider()

    # --- GESTÃO DE RISCO (prioridade máxima) ---
    st.markdown("### 🛡️ Gestão de Risco — Proteção do Capital")
    st.markdown("""
    Estes são os parâmetros **mais críticos** para proteger seu capital.
    Valores agressivos aumentam o retorno potencial, mas também o risco de perdas grandes.
    """)
    with st.expander("**Máx. % do capital por trade** — Quanto investir em cada operação", expanded=True):
        st.markdown("""
        **O que é:** Limite máximo de quanto o robô pode alocar em uma única compra.

        **Como funciona:** Com capital de R$ 100.000 e limite de 2%, o robô nunca compra mais que R$ 2.000 em um único ativo.

        **Impactos:**
        - **Valor baixo (0,5% a 1%):** Mais diversificado, muitas posições pequenas. Reduz risco de concentração.
        - **Valor médio (1,5% a 2%):** Equilíbrio entre diversificação e exposição.
        - **Valor alto (3% a 5%+):** Menos operações, mas cada uma com maior impacto. Aumenta risco.

        **Sugestão:** Iniciantes: 1%. Moderado: 2%. Agressivo: 3%.
        """)
    with st.expander("**Stop-loss (%)** — Quando vender para limitar a perda"):
        st.markdown("""
        **O que é:** Distância máxima de perda aceitável por trade. Ao ser atingida, a posição é vendida automaticamente.

        **Como funciona:** Comprou a R$ 10,00 com stop de 3% → o robô vende se o preço cair para R$ 9,70.

        **Impactos:**
        - **Valor baixo (1%–2%):** Cuts rápidos, menos exposição a quedas, mas mais stops acionados (pode cortar tendências boas).
        - **Valor médio (2,5%–3,5%):** Permite respiro ao preço sem ampliar demais a perda.
        - **Valor alto (4%–6%+):** Mais tolerante a oscilações, mas perdas maiores quando o stop for atingido.

        **Sugestão:** Ações mais voláteis: 3%–4%. Ações estáveis: 2%.
        """)
    with st.expander("**Perda diária máxima (%)** — Parar de operar no dia"):
        st.markdown("""
        **O que é:** Se as perdas do dia atingirem esse percentual do capital, o robô **pausa todas as operações** até o próximo pregão.

        **Como funciona:** Com capital de R$ 100.000 e limite de 2%, ao perder R$ 2.000 no dia o robô pausa e não abre novas posições.

        **Impactos:**
        - **Valor baixo (1%–2%):** Proteção rigorosa. Menos dias ruins podem estourar o limite.
        - **Valor médio (2,5%–3%):** Equilíbrio entre proteção e flexibilidade.
        - **Valor alto (4%–5%+):** Permite dias muito ruins antes de parar. **Risco elevado.**

        **Sugestão:** Conservador: 1,5%–2%. Moderado: 2,5%–3%.
        """)
    with st.expander("**Razão risco/retorno (take-profit)** — Alvo de lucro por trade"):
        st.markdown("""
        **O que é:** Quantas vezes o **risco** você quer como **alvo de lucro**. Ex.: se o risco é 3%, uma razão 2:1 significa alvo de 6%.

        **Como funciona:** Stop a 3% da entrada → alvo a 6% (razão 2). O robô vende quando o preço sobe até o take-profit.

        **Impactos:**
        - **Razão baixa (1:1 – 1,5):** Alvo próximo do stop. Fecha lucros cedo, menos exposição a reversões.
        - **Razão média (2:1 – 2,5):** Boa relação risco/retorno. Padrão para swing trade.
        - **Razão alta (3:1 – 4:1):** Alvo distante. Menos trades fechados no alvo, mais exposição à volta do preço.

        **Sugestão:** Day trade: 1,5. Swing: 2–2,5. Position: 3.
        """)
    with st.expander("**Drawdown máximo (%)** — Parar o robô por queda severa"):
        st.markdown("""
        **O que é:** Se a carteira cair **X%** em relação ao **patrimônio máximo** já alcançado, o robô **para completamente** e exige intervenção humana.

        **Como funciona:** Patrimônio subiu a R$ 110.000 (pico), depois caiu. Com drawdown máximo de 15%, ao atingir R$ 93.500 o robô para.

        **Impactos:**
        - **Valor baixo (5%–10%):** Proteção forte. Para rápido em quedas.
        - **Valor médio (12%–15%):** Permite oscilações normais do mercado.
        - **Valor alto (18%–25%+):** Tolerante, mas **perdas acumuladas podem ser grandes** antes de parar.

        **Sugestão:** Conservador: 8%–10%. Moderado: 12%–15%.
        """)
    with st.expander("**Máx. ordens por dia** — Proteção contra consumo descontrolado"):
        st.markdown("""
        **O que é:** Limite de novas compras (ordens de compra) que o robô pode executar em um único dia.

        **Impactos:** Evita que um bug ou sinal em loop dispare centenas de ordens. Valores típicos: 10 (conservador), 20 (moderado), 30 (agressivo).
        """)

    st.divider()
    st.markdown("### 💰 Capital e Modo de Operação")
    with st.expander("**Capital inicial** e **Modo explicar**"):
        st.markdown("""
        **Capital inicial:** Valor fictício usado na simulação. Não representa dinheiro real. Só altera a escala dos resultados.

        **Modo explicar:** Se ativado, o robô registra as justificativas de cada decisão (compra/venda) em um log. Útil para aprendizado e auditoria.
        """)

    st.divider()
    st.markdown("### 📈 Estratégias de Trading")
    with st.expander("**Momentum** — Cruzamento de médias móveis"):
        st.markdown("""
        Compra quando a média rápida cruza acima da lenta e o RSI confirma. Vende no cruzamento inverso ou RSI elevado.
        **Média rápida/lenta:** Períodos das médias (ex.: 20 e 50). Valores menores = sinais mais sensíveis.
        **RSI min/max:** Filtros de força. RSI baixo na compra evita comprar em alta extrema.
        """)
    with st.expander("**Mean Reversion** — Bandas de Bollinger"):
        st.markdown("""
        Compra em sobrevenda (preço na banda inferior, RSI baixo) e vende em sobrecompra.
        **Período BB / Desvios:** Define a largura das bandas. **RSI sobrevendido/sobrecomprado:** Limiares (ex.: 30 e 70).
        """)
    with st.expander("**Híbrida** — Combina tendência e sentimento"):
        st.markdown("""
        Usa sinais de tendência junto com filtro de sentimento. Ative/desative conforme preferir mais ou menos operações.
        """)

    st.divider()
    st.markdown("### 📊 Grupos de Ativos")
    with st.expander("**Ativos habilitados**"):
        st.markdown("""
        O robô só opera nas ações marcadas como habilitadas. Menos ativos = menos diversificação, mas mais foco.
        Grupos: Brasil (B3), EUA, Dividendos. Marque apenas os que deseja incluir na simulação.
        """)

    st.divider()
    st.markdown("### 🔄 Aprendizado e Memória")
    with st.expander("**Re-treino** e **Modelos de séries temporais**"):
        st.markdown("""
        **Frequência de re-treino:** Com que periodicidade o robô reutiliza os trades passados para ajustar filtros (diário, semanal ou manual).

        **Séries temporais:** Se ativado, usa modelos adicionais para melhorar previsões. Aumenta complexidade e tempo de processamento.
        """)

    st.divider()
    st.markdown("### 🔗 API Brapi e Cotações")
    with st.expander("**Token Brapi** e **Atualização automática**"):
        st.markdown("""
        **Token:** Obtido em brapi.dev/dashboard. Necessário para cotações em tempo real no Market Watch.

        **Atualizar a cada X segundos:** Intervalo de refresh do dashboard. 0 = desligado.
        """)


def page_aprendizados_historico():
    """Página de consulta do histórico de aprendizados do robô."""
    st.markdown(f"## {_icon('history')} Histórico de Aprendizados", unsafe_allow_html=True)
    st.markdown("""
    Aqui estão os aprendizados gerados automaticamente após cada simulação ou backtest.
    Organizados por data, com resumo didático e detalhes das métricas.
    """)
    aprendizados = load_aprendizados()
    if not aprendizados:
        st.info("Nenhum aprendizado ainda. Execute uma **Simulação** ou **Backtest** (menu lateral) para o robô começar a registrar aprendizados.")
        return
    # Filtros
    tipos = list({a.get("tipo", "") for a in aprendizados if a.get("tipo")})
    datas_unicas = sorted({a.get("data", "") for a in aprendizados if a.get("data")}, reverse=True)
    col_f1, col_f2 = st.columns(2)
    with col_f1:
        tipo_filtro = st.selectbox("Filtrar por tipo", ["Todos"] + tipos, key="aprend_tipo")
    with col_f2:
        data_filtro = st.selectbox("Filtrar por data", ["Todas"] + datas_unicas, key="aprend_data")
    filtered = aprendizados
    if tipo_filtro != "Todos":
        filtered = [a for a in filtered if a.get("tipo") == tipo_filtro]
    if data_filtro != "Todas":
        filtered = [a for a in filtered if a.get("data") == data_filtro]
    st.caption(f"{len(filtered)} aprendizados encontrados")
    for a in filtered:
        data_display = a.get("data", "-")
        tipo_display = a.get("tipo", "simulacao")
        tipo_label = {"simulacao": "Simulação", "backtest": "Backtest"}.get(tipo_display, tipo_display)
        with st.expander(f"**{data_display}** — {tipo_label}", expanded=(a == filtered[0])):
            st.markdown(f"**Resumo:** {a.get('resumo', '-')}")
            st.divider()
            st.markdown(a.get("detalhes", ""))
            if a.get("dias"):
                st.caption(f"Período analisado: {a['dias']} dias")


def save_config(config: dict) -> bool:
    """Salva configuração no config.yaml. Retorna True em caso de sucesso."""
    try:
        with (PROJECT_ROOT / "config.yaml").open("w", encoding="utf-8") as f:
            yaml.dump(config, f, default_flow_style=False, allow_unicode=True, sort_keys=False)
        return True
    except Exception:
        return False


def page_configuracoes():
    st.markdown(f"## {_icon('settings')} Configurações", unsafe_allow_html=True)
    st.markdown("Ajuste todos os parâmetros do robô de forma visual. Cada opção tem uma explicação para ajudá-lo a entender o impacto nas operações.")
    config = load_config()

    # --- Conta XP (em destaque) ---
    st.subheader("Conta XP Investimentos")
    st.caption("Configure aqui a conta de onde sairão os recursos para trading.")
    with st.expander("Conta XP — Número da conta e servidor (MT5)", expanded=True):
        mt5_cfg = config.get("mt5", {})
        _sv = (mt5_cfg.get("server") or "XMPT5-DEMO").strip().upper()
        _sv_idx = 1 if "PRD" in _sv else 0
        xp_login = st.text_input(
            "Número da sua conta XP",
            value=str(mt5_cfg.get("login", "") or os.environ.get("MT5_LOGIN", "")),
            placeholder="Ex: 12345678",
            help="O mesmo número que você usa no app XP e no login do MetaTrader 5.",
            key="xp_conta_numero",
        )
        xp_servidor = st.selectbox(
            "Servidor (conta demo ou real)",
            ["XMPT5-DEMO", "XMPT5-PRD"],
            index=_sv_idx,
            format_func=lambda x: "XMPT5-DEMO — Conta demo (sem dinheiro real)" if "DEMO" in x else "XMPT5-PRD — Conta real",
            help="Use DEMO para testes. PRD para operar com dinheiro real.",
            key="xp_servidor",
        )
        st.warning("**Senha:** Não coloque aqui. Use variável de ambiente: `export MT5_PASSWORD=sua_senha`")
        usar_xp = st.checkbox(
            "Usar conta XP para operar (em vez de simulação)",
            value=config.get("executor", {}).get("type", "simulation") == "mt5",
            help="Se marcado, o robô enviará ordens reais para sua conta XP via MT5.",
            key="xp_usar",
        )
        col_xp1, col_xp2 = st.columns(2)
        with col_xp1:
            if st.button("Ativar conta XP (salvar e sair da simulação)", type="primary", key="btn_ativar_xp"):
                cfg = load_config()
                cfg["mode"] = "mt5"
                cfg["executor"] = {"type": "mt5"}
                cfg.setdefault("mt5", {})["enabled"] = True
                cfg["mt5"]["login"] = str(xp_login or "").strip()
                cfg["mt5"]["server"] = str(xp_servidor or "XMPT5-DEMO").strip()
                if save_config(cfg):
                    st.success("Conta XP ativada! Modo real configurado.")
                    st.rerun()
                else:
                    st.error("Erro ao salvar. Verifique permissões do arquivo config.yaml.")
        with col_xp2:
            if st.button("Verificar acesso conta XP", key="btn_verificar_xp"):
                from verify_connections import verify_mt5
                r = verify_mt5(str(xp_login or "").strip() or None, str(xp_servidor or "XMPT5-DEMO").strip())
                if r["ok"]:
                    st.success(r["message"])
                    if r.get("details", {}).get("balance") is not None:
                        st.caption(f"Saldo: R$ {r['details']['balance']:,.2f}")
                else:
                    st.error(r["message"])
                    st.caption("Abra o MetaTrader 5, faça login na conta XP e tente novamente.")

    # --- Atalhos: Perfis de risco ---
    st.subheader("Perfil de risco rápido")
    st.caption("Escolha um perfil para aplicar valores sugeridos de risco. Você pode ajustar manualmente depois.")
    risk_preset = st.radio(
        "Perfil",
        ["conservador", "moderado", "agressivo", "meta_alta"],
        format_func=lambda x: {
            "conservador": "Conservador – Menor risco",
            "moderado": "Moderado – Equilíbrio",
            "agressivo": "Agressivo – Mais operações",
            "meta_alta": "Meta 10% semanal – Máxima performance",
        }[x],
        horizontal=True,
    )
    presets = {
        "conservador": {
            "max_capital_per_trade_pct": 0.01,
            "stop_loss_pct": 0.02,
            "take_profit_rr": 2.5,
            "daily_loss_limit_pct": 0.02,
            "max_drawdown_pct": 0.10,
            "max_orders_per_day": 10,
        },
        "moderado": {
            "max_capital_per_trade_pct": 0.02,
            "stop_loss_pct": 0.03,
            "take_profit_rr": 2.0,
            "daily_loss_limit_pct": 0.03,
            "max_drawdown_pct": 0.15,
            "max_orders_per_day": 20,
        },
        "agressivo": {
            "max_capital_per_trade_pct": 0.03,
            "stop_loss_pct": 0.04,
            "take_profit_rr": 1.5,
            "daily_loss_limit_pct": 0.05,
            "max_drawdown_pct": 0.20,
            "max_orders_per_day": 30,
        },
        "meta_alta": {
            "max_capital_per_trade_pct": 0.05,
            "stop_loss_pct": 0.04,
            "take_profit_rr": 2.5,
            "daily_loss_limit_pct": 0.06,
            "max_drawdown_pct": 0.25,
            "max_orders_per_day": 40,
        },
    }
    risk_defaults = presets[risk_preset]

    # --- Capital (simulação) e Modo explicar ---
    executor_type = "mt5" if usar_xp else "simulation"
    mt5_login = xp_login
    mt5_server = xp_servidor
    with st.expander("Capital, meta semanal e modo explicar", expanded=True):
        meta_semanal = st.slider(
            "Meta de ganho semanal (%)",
            min_value=1,
            max_value=20,
            value=int((config.get("general", {}).get("meta_semanal_pct", 0.10)) * 100),
            step=1,
            help="Objetivo semanal em %. Meta 10% = robô configurado para buscar alto retorno. Mercado real: 1–3% semanal já é excelente.",
            key="meta_semanal",
        ) / 100
        if usar_xp:
            st.info("Modo conta XP ativo. O saldo vem da sua conta conectada ao MT5.")
            initial_capital = float(config.get("general", {}).get("initial_capital", 100_000))
        else:
            initial_capital = st.number_input(
                "Capital inicial (R$) — simulação",
                min_value=100.0,
                max_value=10_000_000.0,
                value=float(config.get("general", {}).get("initial_capital", 100_000)),
                step=100.0,
                help="Valor fictício. Apenas para modo simulação.",
                key="cap_sim",
            )
        explain_mode = st.toggle(
            "Modo explicar",
            value=config.get("dashboard", {}).get("explain_mode_default", True),
            help="Registra justificativas detalhadas de cada decisão.",
        )

    # --- API Brapi (tempo real) ---
    with st.expander("API Brapi (cotações em tempo real)", expanded=True):
        brapi_token = st.text_input(
            "Token Brapi",
            value=config.get("dashboard", {}).get("brapi_token", ""),
            type="password",
            help="Token para acesso à API brapi.dev. Obtenha em brapi.dev/dashboard.",
        )
        auto_refresh = st.number_input(
            "Atualizar dashboard a cada (segundos)",
            min_value=0,
            max_value=300,
            value=config.get("dashboard", {}).get("auto_refresh_seconds", 30),
            step=5,
            help="0 = desligado.",
        )

    # --- Gestão de risco ---
    with st.expander("Gestão de risco (proteção do capital)", expanded=True):
        st.caption("Esses limites protegem seu capital simulado. Ajuste com cuidado para maximizar performance e reduzir exposição.")
        col1, col2 = st.columns(2)
        with col1:
            max_capital_per_trade = st.slider(
                "Máx. % do capital por trade",
                min_value=0.5,
                max_value=10.0,
                value=float(config.get("risk", {}).get("max_capital_per_trade_pct", 0.02)) * 100,
                step=0.5,
                help="Limite de quanto investir em uma única operação. Valores menores = mais diversificação.",
            ) / 100
            stop_loss = st.slider(
                "Stop-loss (%)",
                min_value=1.0,
                max_value=10.0,
                value=float(config.get("risk", {}).get("stop_loss_pct", 0.03)) * 100,
                step=0.5,
                help="Distância máxima de perda por trade. Acionado quando o preço cai até esse percentual.",
            ) / 100
            daily_loss_limit = st.slider(
                "Perda diária máxima (%)",
                min_value=1.0,
                max_value=10.0,
                value=float(config.get("risk", {}).get("daily_loss_limit_pct", 0.03)) * 100,
                step=0.5,
                help="Ao atingir, o robô pausa operações no dia para evitar prejuízos maiores.",
            ) / 100
        with col2:
            take_profit_rr = st.slider(
                "Razão risco/retorno (take-profit)",
                min_value=1.0,
                max_value=4.0,
                value=float(config.get("risk", {}).get("take_profit_rr", 2.0)),
                step=0.25,
                help="Alvo de lucro em múltiplos do risco. Ex.: 2 = se risco é 3%, alvo é 6%.",
            )
            max_drawdown = st.slider(
                "Drawdown máximo (%)",
                min_value=5.0,
                max_value=30.0,
                value=float(config.get("risk", {}).get("max_drawdown_pct", 0.15)) * 100,
                step=1.0,
                help="Se a carteira cair mais que isso em relação ao pico, o robô para e exige intervenção.",
            ) / 100
            max_orders_per_day = st.number_input(
                "Máx. ordens por dia",
                min_value=5,
                max_value=100,
                value=int(config.get("risk", {}).get("max_orders_per_day", 20)),
                step=5,
                help="Proteção extra: limita novas compras por dia para evitar consumo descontrolado.",
            )

        if st.button("Aplicar perfil " + risk_preset, key="apply_preset"):
            r = config.get("risk", {})
            r.update(risk_defaults)
            config["risk"] = r
            if risk_preset == "meta_alta":
                config.setdefault("general", {})["meta_semanal_pct"] = 0.10
            if save_config(config):
                st.success("Perfil aplicado! Os sliders abaixo foram atualizados.")
            st.rerun()

    # --- Estratégias ---
    with st.expander("Estratégias de trading", expanded=True):
        st.caption("Ative ou desative cada estratégia. Cada uma usa indicadores diferentes (médias, RSI, Bandas de Bollinger).")
        strat_cfg = config.get("strategies", {})
        momentum_enabled = st.toggle("Momentum (cruzamento de médias)", value=strat_cfg.get("momentum", {}).get("enabled", True))
        if momentum_enabled:
            m1, m2 = st.columns(2)
            with m1:
                fast_ma = st.number_input("Média rápida (dias)", min_value=5, max_value=50, value=strat_cfg.get("momentum", {}).get("fast_ma", 20), key="m_fast")
                rsi_buy = st.number_input("RSI mínimo para compra", min_value=10, max_value=50, value=strat_cfg.get("momentum", {}).get("rsi_buy", 30), key="m_rsi_buy")
            with m2:
                slow_ma = st.number_input("Média lenta (dias)", min_value=20, max_value=200, value=strat_cfg.get("momentum", {}).get("slow_ma", 50), key="m_slow")
                rsi_sell = st.number_input("RSI máximo antes de venda", min_value=50, max_value=90, value=strat_cfg.get("momentum", {}).get("rsi_sell", 70), key="m_rsi_sell")
        else:
            fast_ma, slow_ma, rsi_buy, rsi_sell = 20, 50, 30, 70

        mean_reversion_enabled = st.toggle("Mean reversion (Bandas de Bollinger)", value=strat_cfg.get("mean_reversion", {}).get("enabled", True))
        if mean_reversion_enabled:
            mr1, mr2 = st.columns(2)
            with mr1:
                bb_period = st.number_input("Período Bandas Bollinger", min_value=10, max_value=50, value=strat_cfg.get("mean_reversion", {}).get("bb_period", 20), key="mr_bb")
                rsi_oversold = st.number_input("RSI sobrevendido", min_value=10, max_value=40, value=strat_cfg.get("mean_reversion", {}).get("rsi_oversold", 30), key="mr_over")
            with mr2:
                bb_std = st.number_input("Desvios da banda", min_value=1.0, max_value=3.0, value=float(strat_cfg.get("mean_reversion", {}).get("bb_std", 2.0)), step=0.1, key="mr_std")
                rsi_overbought = st.number_input("RSI sobrecomprado", min_value=60, max_value=90, value=strat_cfg.get("mean_reversion", {}).get("rsi_overbought", 70), key="mr_ob")
        else:
            bb_period, bb_std, rsi_oversold, rsi_overbought = 20, 2.0, 30, 70

        hybrid_enabled = st.toggle("Híbrida (tendência + sentimento)", value=strat_cfg.get("hybrid", {}).get("enabled", True))

    # --- 3 Grupos de ativos ---
    with st.expander("Grupos de ativos para trade", expanded=True):
        st.caption("Habilite ou desabilite cada ação. O robô opera apenas nas ações marcadas. Logos e nomes vêm da Brapi.")
        assets_cfg = config.get("assets", {})
        asset_groups = assets_cfg.get("asset_groups", {})
        DEFAULT_GROUPS = {
            "br_melhores": {"label": "20 melhores B3", "tickers_enabled": {"PETR4.SA": True, "VALE3.SA": True, "ITUB4.SA": True, "BBDC4.SA": True, "B3SA3.SA": True}},
            "usa_melhores": {"label": "20 melhores USA", "tickers_enabled": {"AAPL": True, "MSFT": True, "NVDA": True, "GOOGL": True}},
            "dividendos": {"label": "20 dividendos", "tickers_enabled": {"TAEE11.SA": True, "CPLE6.SA": True, "KO": True, "PEP": True}},
        }
        groups_to_edit = asset_groups if asset_groups else DEFAULT_GROUPS
        all_tickers = list({t for g in groups_to_edit.values() for t in g.get("tickers_enabled", {})})
        token_br = config.get("dashboard", {}).get("brapi_token") or os.environ.get("BRAPI_TOKEN", "")
        ticker_info = get_ticker_info(all_tickers, token_br) if token_br else {}
        new_asset_groups = {}
        for gkey, gdata in groups_to_edit.items():
            label = gdata.get("label", gkey)
            te = gdata.get("tickers_enabled", {})
            st.markdown(f"**{label}**")
            for ticker, enabled in te.items():
                info = ticker_info.get(ticker, {})
                name = info.get("name", "")
                logo = info.get("logo", "")
                row = st.columns([1, 8, 2])
                with row[0]:
                    if logo:
                        # st.image não suporta SVG; usar HTML para exibir logos
                        st.markdown(
                            f'<img src="{logo}" width="36" height="36" style="object-fit:contain"/>',
                            unsafe_allow_html=True,
                        )
                    else:
                        st.caption(ticker)
                with row[1]:
                    display_name = f"{name}" if name else ticker
                    st.caption(f"**{ticker}** — {display_name}" if len(display_name) < 50 else f"**{ticker}** — {display_name[:47]}...")
                with row[2]:
                    new_asset_groups.setdefault(gkey, {"label": label, "tickers_enabled": {}})
                    new_asset_groups[gkey]["tickers_enabled"][ticker] = st.checkbox("Habilitar", value=enabled, key=f"ag_{gkey}_{ticker}")
            st.divider()
        top_b3 = assets_cfg.get("auto_select_top_n_b3", 10)
        top_global = assets_cfg.get("auto_select_top_n_global", 10)
        b3_candidates = list(new_asset_groups.get("br_melhores", {}).get("tickers_enabled", {}).keys())
        global_candidates = list(new_asset_groups.get("usa_melhores", {}).get("tickers_enabled", {}).keys())

    # --- Aprendizado ---
    with st.expander("Aprendizado e memória", expanded=False):
        learn_cfg = config.get("learning", {})
        retrain = st.selectbox(
            "Frequência de re-treino do modelo",
            ["daily", "weekly", "manual"],
            index=["daily", "weekly", "manual"].index(learn_cfg.get("retrain_frequency", "weekly")),
            format_func=lambda x: {"daily": "Diário", "weekly": "Semanal", "manual": "Manual"}[x],
            help="Com que frequência o modelo aprende com os trades passados.",
        )
        use_ts = st.toggle("Usar modelos de séries temporais", value=learn_cfg.get("use_time_series_models", True))

    # --- Salvar ---
    st.divider()
    if st.button("Salvar configurações", type="primary"):
        new_config = {
            "mode": "simulation" if executor_type == "simulation" else "mt5",
            "timeframe": config.get("timeframe", "1d"),
            "executor": {"type": executor_type},
            "general": {
                "initial_capital": initial_capital,
                "base_currency": config.get("general", {}).get("base_currency", "BRL"),
                "timezone": config.get("general", {}).get("timezone", "America/Sao_Paulo"),
                "meta_semanal_pct": meta_semanal,
            },
            "risk": {
                "max_capital_per_trade_pct": max_capital_per_trade,
                "stop_loss_pct": stop_loss,
                "take_profit_rr": take_profit_rr,
                "daily_loss_limit_pct": daily_loss_limit,
                "max_drawdown_pct": max_drawdown,
                "max_orders_per_day": max_orders_per_day,
            },
            "strategies": {
                "momentum": {
                    "enabled": momentum_enabled,
                    "fast_ma": fast_ma,
                    "slow_ma": slow_ma,
                    "rsi_period": 14,
                    "rsi_buy": rsi_buy,
                    "rsi_sell": rsi_sell,
                },
                "mean_reversion": {
                    "enabled": mean_reversion_enabled,
                    "bb_period": bb_period,
                    "bb_std": bb_std,
                    "rsi_period": 14,
                    "rsi_oversold": rsi_oversold,
                    "rsi_overbought": rsi_overbought,
                },
                "hybrid": {"enabled": hybrid_enabled},
            },
            "assets": {
                "auto_select_top_n_b3": top_b3,
                "auto_select_top_n_global": top_global,
                "b3_candidates": b3_candidates or ["PETR4.SA", "VALE3.SA"],
                "global_candidates": global_candidates or ["AAPL", "MSFT"],
                "asset_groups": new_asset_groups if new_asset_groups else config.get("assets", {}).get("asset_groups", {}),
            },
            "learning": {
                "retrain_frequency": retrain,
                "use_time_series_models": use_ts,
            },
            "dashboard": {
                "explain_mode_default": explain_mode,
                "brapi_token": brapi_token or config.get("dashboard", {}).get("brapi_token", ""),
                "auto_refresh_seconds": int(auto_refresh),
            },
            "mt5": {
                "enabled": executor_type == "mt5",
                "login": str(mt5_login or "").strip(),
                "server": str(mt5_server or "XMPT5-DEMO").strip(),
            },
        }
        if save_config(new_config):
            st.success("Configurações salvas! Conta XP e modo real aplicados.")
            st.rerun()
        else:
            st.error("Erro ao salvar. Verifique se o arquivo config.yaml existe e tem permissão de escrita.")



def run_backtest_from_dashboard():
    """Executa backtest e retorna resultado."""
    from backtester import run_example_backtest
    config = load_config()
    return run_example_backtest(config=config, strategy_name="momentum")


def run_simulation_from_dashboard(days: int = 60):
    """Executa simulação e retorna resultado."""
    from trading_engine import run_simulation
    config = load_config()
    return run_simulation(config=config, days=days)


def _inject_graphical_theme():
    """Aplica tema estilo TradingView/fintech: minimalista, alto contraste WCAG AA."""
    st.markdown("""
    <style>
    /* Paleta TradingView/fintech: #131722 fundo, #2962ff accent, #26a69a bull, #ef5350 bear */
    [data-testid="stAppViewContainer"] { background: #131722; }
    [data-testid="stSidebar"] { background: #1e222d; border-right: 1px solid #2a2e39; }
    
    /* Textos - alto contraste WCAG AA (mín. 4.5:1) em TODAS as telas */
    .stMarkdown, .stMarkdown p, [data-testid="stMarkdown"] p { color: #ffffff !important; }
    [data-testid="stAppViewContainer"] h1, [data-testid="stAppViewContainer"] h2, [data-testid="stAppViewContainer"] h3 { color: #ffffff !important; font-weight: 700 !important; }
    [data-testid="stAppViewContainer"] .stCaption { color: #d1d4dc !important; }
    [data-testid="stAppViewContainer"] label { color: #e2e8f0 !important; font-weight: 500 !important; }
    [data-testid="stAppViewContainer"] .stMetric label { color: #d1d4dc !important; }
    [data-testid="stAppViewContainer"] .stMetric [data-testid="stMetricValue"] { color: #ffffff !important; font-weight: 700 !important; }
    [data-testid="stAppViewContainer"] .stMetric [data-testid="stMetricDelta"] { color: #e2e8f0 !important; font-weight: 600 !important; }
    [data-testid="stAppViewContainer"] .stCheckbox label { color: #e2e8f0 !important; }
    [data-testid="stAppViewContainer"] .stSlider label { color: #e2e8f0 !important; }
    [data-testid="stAppViewContainer"] .stSelectbox label { color: #e2e8f0 !important; }
    [data-testid="stAppViewContainer"] .stNumberInput label { color: #e2e8f0 !important; }
    [data-testid="stAppViewContainer"] .stRadio label { color: #e2e8f0 !important; }
    [data-testid="stAppViewContainer"] .stTextInput label { color: #e2e8f0 !important; }
    
    /* Sidebar - alto contraste, fontes maiores */
    [data-testid="stSidebar"] { font-size: 1rem !important; }
    [data-testid="stSidebar"] .stMarkdown, [data-testid="stSidebar"] .stMarkdown p { color: #ffffff !important; font-size: 1.05rem !important; line-height: 1.5 !important; }
    [data-testid="stSidebar"] .stMarkdown h1, [data-testid="stSidebar"] .stMarkdown h2, [data-testid="stSidebar"] .stMarkdown h3 { color: #ffffff !important; font-size: 1.35rem !important; font-weight: 700 !important; }
    [data-testid="stSidebar"] label { color: #ffffff !important; font-weight: 600 !important; font-size: 1.05rem !important; }
    [data-testid="stSidebar"] [role="radiogroup"] label { color: #ffffff !important; font-size: 1.05rem !important; padding: 0.4rem 0 !important; }
    [data-testid="stSidebar"] .stSubheader { color: #ffffff !important; font-size: 1.1rem !important; font-weight: 600 !important; }
    [data-testid="stSidebar"] .stCaption { color: #e2e8f0 !important; font-size: 0.95rem !important; }
    [data-testid="stSidebar"] p, [data-testid="stSidebar"] span { color: #ffffff !important; font-size: 1rem !important; }
    [data-testid="stSidebar"] input[type="number"] { background: #131722 !important; color: #ffffff !important; border-color: #3b82f6 !important; font-size: 1rem !important; padding: 0.5rem !important; }
    [data-testid="stSidebar"] input[type="number"]::-webkit-inner-spin-button { filter: invert(1); opacity: 0.9; }
    
    /* Sidebar botões - maiores, alto contraste */
    [data-testid="stSidebar"] button {
        background: #2962ff !important;
        color: #ffffff !important;
        border: 1px solid #2962ff !important;
        font-weight: 600 !important;
        font-size: 1rem !important;
        padding: 0.6rem 1rem !important;
    }
    [data-testid="stSidebar"] button:hover {
        background: #1e53e5 !important;
        color: #ffffff !important;
        border-color: #1e53e5 !important;
    }
    [data-testid="stSidebar"] button[kind="primary"],
    [data-testid="stSidebar"] button[data-testid*="primary"] {
        background: #2962ff !important;
        color: #ffffff !important;
        font-size: 1rem !important;
    }
    /* Sidebar warning/info - texto legível */
    [data-testid="stSidebar"] [data-testid="stAlert"] { font-size: 0.95rem !important; }
    [data-testid="stSidebar"] [data-testid="stAlert"] p { color: #0f172a !important; font-size: 0.95rem !important; font-weight: 500 !important; }
    
    /* Cards - fundo #1e222d padrão TradingView */
    .tradebot-card {
        background: #1e222d;
        border: 1px solid #2a2e39;
        border-radius: 8px;
        padding: 1rem 1.25rem;
        margin-bottom: 1rem;
    }
    .tradebot-card-value { font-size: 1.5rem; font-weight: 700; color: #ffffff !important; }
    .tradebot-card-label { font-size: 0.85rem; color: #d1d4dc !important; margin-top: 0.25rem; }
    .tradebot-badge { display: inline-block; padding: 0.2rem 0.6rem; border-radius: 4px; font-size: 0.75rem; font-weight: 600; background: #2962ff; color: #ffffff; }
    .tradebot-status-live { display: inline-flex; align-items: center; gap: 0.4rem; font-size: 0.85rem; font-weight: 600; color: #26a69a !important; }
    .tradebot-status-live::before { content: ""; width: 6px; height: 6px; background: #26a69a; border-radius: 50%; animation: pulse 1.5s infinite; }
    @keyframes pulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.5; } }
    
    /* Asset - verde/vermelho TradingView */
    .tradebot-asset-row { display: flex; align-items: center; gap: 0.75rem; padding: 0.5rem 0; border-bottom: 1px solid #2a2e39; }
    .tradebot-asset-row:last-child { border-bottom: none; }
    .tradebot-asset-logo { width: 32px; height: 32px; object-fit: contain; border-radius: 4px; }
    .tradebot-asset-ticker { font-weight: 700; color: #e2e8f0 !important; }
    .tradebot-asset-price { color: #d1d4dc !important; font-size: 0.9rem; font-weight: 500 !important; }
    .tradebot-var-pos { color: #26a69a !important; font-weight: 600; }
    .tradebot-var-neg { color: #ef5350 !important; font-weight: 600; }
    
    /* Decisões - borda verde/vermelho TradingView */
    .tradebot-decision { padding: 0.75rem; margin-bottom: 0.5rem; border-radius: 6px; border-left: 4px solid; background: #1e222d; }
    .tradebot-decision-buy { border-left-color: #26a69a; }
    .tradebot-decision-sell { border-left-color: #ef5350; }
    .tradebot-decision-ticker { font-weight: 700; font-size: 1rem; color: #e2e8f0 !important; }
    .tradebot-decision-reason { font-size: 0.85rem; color: #d1d4dc !important; margin-top: 0.25rem; }
    
    /* Selectbox, inputs, sliders - contraste legível (evitar fundo branco + texto claro) */
    [data-baseweb="select"] div, [data-baseweb="select"] span, [data-baseweb="select"] [role="combobox"] {
        background: #1e222d !important;
        color: #ffffff !important;
        border-color: #2a2e39 !important;
    }
    [data-baseweb="select"] > div:first-child {
        background: #1e222d !important;
        color: #ffffff !important;
        border: 1px solid #3b82f6 !important;
    }
    [data-baseweb="popover"] { background: #1e222d !important; color: #ffffff !important; border: 1px solid #2a2e39 !important; }
    [data-baseweb="popover"] li, [data-baseweb="popover"] [role="option"] { color: #e2e8f0 !important; }
    [data-baseweb="input"] input, [data-testid="stTextInput"] input {
        background: #1e222d !important;
        color: #ffffff !important;
        border: 1px solid #2a2e39 !important;
    }
    [data-testid="stAppViewContainer"] input, [data-testid="stAppViewContainer"] textarea {
        color: #ffffff !important;
        background: #1e222d !important;
        border: 1px solid #2a2e39 !important;
    }
    input::placeholder, textarea::placeholder { color: #9ca3af !important; opacity: 1; }
    [data-baseweb="slider"] span, [data-baseweb="slider"] [role="slider"] { color: #ffffff !important; }
    
    /* Expanders - alto contraste para legibilidade (Tutorial, Configurações) */
    [data-testid="stExpander"] .stMarkdown, [data-testid="stExpander"] .stMarkdown p,
    [data-testid="stExpander"] [data-testid="stMarkdown"], [data-testid="stExpander"] li { color: #ffffff !important; font-size: 1rem !important; }
    [data-testid="stExpander"] summary { color: #ffffff !important; font-weight: 600 !important; }
    [data-testid="stAppViewContainer"] .stDataFrame { color: #e2e8f0 !important; }
    [data-testid="stAppViewContainer"] .stDataFrame td, [data-testid="stAppViewContainer"] .stDataFrame th {
        color: #e2e8f0 !important;
        background: #1e222d !important;
    }
    [data-testid="stAppViewContainer"] hr { border-color: #2a2e39 !important; }
    /* Alertas (st.error, st.warning, st.info, st.success) - fundo claro + texto escuro */
    [data-testid="stAlert"], .stAlert, [data-testid="stAlert"] > div {
        background-color: #f8fafc !important;
        color: #0f172a !important;
        border: 1px solid #cbd5e1 !important;
        font-weight: 500 !important;
        font-size: 1rem !important;
    }
    [data-testid="stAlert"] p, .stAlert p, [data-testid="stAlert"] span, [data-testid="stAlert"] div { color: #0f172a !important; }
    [data-testid="stAlert"] strong, .stAlert strong { color: #0c4a6e !important; }
    /* Sidebar: alertas fundo branco, texto escuro, fonte maior */
    [data-testid="stSidebar"] [data-testid="stAlert"], [data-testid="stSidebar"] .stAlert {
        background-color: #ffffff !important;
        color: #0f172a !important;
        border: 1px solid #e2e8f0 !important;
        font-size: 1rem !important;
    }
    [data-testid="stSidebar"] [data-testid="stAlert"] p,
    [data-testid="stSidebar"] [data-testid="stAlert"] span,
    [data-testid="stSidebar"] [data-testid="stAlert"] div { color: #0f172a !important; font-size: 1rem !important; }
    
    /* Botões área principal - azul TradingView */
    [data-testid="stAppViewContainer"] button {
        background: #2962ff !important;
        color: #ffffff !important;
        border: 1px solid #2962ff !important;
        font-weight: 600 !important;
    }
    [data-testid="stAppViewContainer"] button:hover {
        background: #1e53e5 !important;
        color: #ffffff !important;
    }
    
    /* Toggle/Switch - contraste legível */
    [data-baseweb="checkbox"] label { color: #e2e8f0 !important; }
    
    /* Dataframe - células com contraste adequado */
    [data-testid="stDataFrame"] [data-testid="stDataFrameResizable"] {
        background: #1e222d !important;
    }
    .stDataFrame [data-testid="stDataFrameColumnHeader"], .stDataFrame th {
        background: #2a2e39 !important;
        color: #ffffff !important;
        font-weight: 600 !important;
    }
    .stDataFrame td { color: #e2e8f0 !important; }
    </style>
    """, unsafe_allow_html=True)


def main():
    st.set_page_config(page_title="TradeBot - Paper Trading", layout="wide", page_icon=None)
    _inject_graphical_theme()

    # Sidebar - estilo TradeBot
    with st.sidebar:
        st.markdown(f'### {_icon("chart", "#ffffff")} TradeBot', unsafe_allow_html=True)
        _mc = load_config()
        if _mc.get("executor", {}).get("type") == "mt5" and _mc.get("mt5", {}).get("enabled"):
            st.markdown("**CONTA REAL**")
        else:
            st.markdown("**Configure conta XP**")
        st.divider()
        st.markdown("**NAVEGAÇÃO**")

    # --- Executar robô (somente modo real) ---
    st.sidebar.divider()
    st.sidebar.markdown('<div style="font-size:1.1rem;font-weight:600;color:#ffffff">Executar robô</div>', unsafe_allow_html=True)
    if st.sidebar.button("Rodar ao vivo (conta XP)", type="primary", use_container_width=True):
        with st.spinner("Executando robô ao vivo..."):
            result = run_live_from_dashboard()
        if "error" in result:
            st.sidebar.error(result["error"])
        else:
            real = result.get("real_orders", False)
            st.sidebar.success(f"Concluído! Patrimônio: R$ {result.get('equity', 0):,.2f}")
            st.rerun()

    config = load_config()
    refresh_sec = config.get("dashboard", {}).get("auto_refresh_seconds", 0)
    refresh_sec = st.sidebar.number_input(
        "Atualizar a cada (segundos)",
        min_value=0,
        max_value=300,
        value=refresh_sec,
        step=5,
        help="0 = desligado. Dados Brapi serão atualizados automaticamente.",
    )
    if refresh_sec != config.get("dashboard", {}).get("auto_refresh_seconds"):
        cfg = config.copy()
        cfg.setdefault("dashboard", {})["auto_refresh_seconds"] = refresh_sec
        save_config(cfg)

    # Ordem moderna: Início → Dashboard → Mercado → Execução → Histórico → Insights → Ajuda → Configurações
    page = st.sidebar.radio(
        "Página",
        [
            "Início",
            "Dashboard",
            "Market Watch",
            "Robô ao vivo",
            "Posições",
            "Histórico de Trades",
            "Estratégias",
            "Histórico de Aprendizados",
            "Como funciona",
            "Tutorial",
            "Configurações",
        ],
        label_visibility="collapsed",
    )

    st.sidebar.divider()
    _cfg = load_config()
    if _cfg.get("executor", {}).get("type") == "mt5" and _cfg.get("mt5", {}).get("enabled"):
        st.sidebar.warning("**CONTA REAL** — Ordens via MT5/XP")
    else:
        st.sidebar.error("**Configure conta XP** em Configurações")
    if page == "Início":
        page_inicio()
    elif page == "Dashboard":
        page_dashboard()
    elif page == "Market Watch":
        page_melhores_acoes()
    elif page == "Robô ao vivo":
        page_robo_ao_vivo()
    elif page == "Posições":
        page_operacoes()
    elif page == "Histórico de Trades":
        page_historico()
    elif page == "Estratégias":
        page_aprendizado()
    elif page == "Histórico de Aprendizados":
        page_aprendizados_historico()
    elif page == "Como funciona":
        page_como_funciona()
    elif page == "Tutorial":
        page_tutorial()
    else:
        page_configuracoes()

    # Auto-refresh: recarrega a página após X segundos
    if refresh_sec > 0 and page not in ("Configurações", "Robô ao vivo", "Início", "Posições", "Como funciona", "Tutorial"):
        time.sleep(refresh_sec)
        st.rerun()


if __name__ == "__main__":
    main()
