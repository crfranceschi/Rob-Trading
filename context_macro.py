"""
Contexto macro: notícias, sentimento e commodities.

Usa APIs gratuitas (NewsAPI, Finnhub) e yfinance para obter
sentiment score e preços de petróleo, ouro etc.
"""

from __future__ import annotations

import os
from typing import Any

import requests
import yfinance as yf

# Fallback para análise de sentimento quando não houver API de notícias
try:
    from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
    VADER_AVAILABLE = True
except ImportError:
    VADER_AVAILABLE = False


COMMODITY_TICKERS = {
    "petroleo": "CL=F",
    "ouro": "GC=F",
}


def fetch_news_sentiment() -> dict[str, float]:
    """
    Busca notícias e calcula sentimento geral.

    Tenta NewsAPI ou Finnhub; se não houver chave, retorna neutro.
    """
    scores = {}
    # Finnhub (free tier)
    api_key = os.getenv("FINNHUB_API_KEY", "")
    if api_key:
        try:
            r = requests.get(
                "https://finnhub.io/api/v1/news?category=general",
                params={"token": api_key},
                timeout=10,
            )
            if r.ok:
                articles = r.json()[:10]
                texts = [a.get("headline", "") + " " + a.get("summary", "") for a in articles]
                scores["global"] = _analyze_sentiment_list(texts)
        except Exception:
            pass
    if not scores:
        scores["global"] = 0.0  # neutro
    return scores


def _analyze_sentiment_list(texts: list[str]) -> float:
    if not texts or not VADER_AVAILABLE:
        return 0.0
    analyzer = SentimentIntensityAnalyzer()
    scores = [analyzer.polarity_scores(t)["compound"] for t in texts if t]
    return sum(scores) / len(scores) if scores else 0.0


def fetch_commodity_prices() -> dict[str, float]:
    """Coleta preços de petróleo e ouro via yfinance."""
    result = {}
    for name, ticker in COMMODITY_TICKERS.items():
        try:
            t = yf.Ticker(ticker)
            hist = t.history(period="5d")
            if not hist.empty:
                result[name] = float(hist["Close"].iloc[-1])
        except Exception:
            result[name] = 0.0
    return result


def get_context_macro() -> dict[str, Any]:
    """
    Retorna contexto macro completo: sentimento e commodities.
    """
    sentiment = fetch_news_sentiment()
    commodities = fetch_commodity_prices()
    return {
        "global_sentiment_score": sentiment.get("global", 0.0),
        "commodities": commodities,
    }
