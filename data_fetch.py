from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Iterable, List, Optional

import pandas as pd
import yfinance as yf


DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)


@dataclass
class PriceDataRequest:
  """
  Representa um pedido de dados de preços históricos.

  Attributes
  ----------
  tickers:
      Lista de códigos dos ativos (por exemplo, \"PETR4.SA\", \"AAPL\").
  period_years:
      Quantos anos de histórico serão baixados (1–3 anos para swing/position).
  period_days:
      Alternativa: número de dias (ex: 30 para último mês). Se definido, prevalece sobre period_years.
  interval:
      Timeframe dos candles. Para este projeto usamos \"1d\" (diário).
  brapi_token:
      Token Brapi opcional. Se fornecido, usa Brapi em vez de yfinance para dados mais estáveis.
  """

  tickers: List[str]
  period_years: int = 2
  period_days: Optional[int] = None
  interval: str = "1d"
  brapi_token: Optional[str] = None


def _compute_start_date(period_years: int) -> datetime:
  return datetime.now() - timedelta(days=365 * period_years)


def _download_via_brapi(request: PriceDataRequest) -> pd.DataFrame | None:
  """Tenta baixar via Brapi. Retorna None se falhar ou sem token."""
  if not request.brapi_token or not request.tickers:
    return None
  try:
    from brapi_client import get_historical_ohlc
    days = request.period_days or (request.period_years * 365)
    if days <= 30:
      range_str = "1mo"
    elif days <= 60:
      range_str = "2mo"
    elif days <= 90:
      range_str = "3mo"
    elif days <= 180:
      range_str = "6mo"
    elif days <= 365:
      range_str = "1y"
    else:
      range_str = "2y"
    rows = []
    for r in get_historical_ohlc(request.tickers, request.brapi_token, range_period=range_str, interval=request.interval):
      sym = r.get("symbol", "")
      orig = next((t for t in request.tickers if t.replace(".SA", "") == sym or t == sym), sym)
      hdp = r.get("historicalDataPrice", [])
      for bar in hdp:
        ts = bar.get("date")
        dt = datetime.fromtimestamp(ts) if isinstance(ts, (int, float)) else datetime.now()
        rows.append({
          "date": dt.strftime("%Y-%m-%d"),
          "ticker": orig,
          "Open": bar.get("open", 0),
          "High": bar.get("high", 0),
          "Low": bar.get("low", 0),
          "Close": bar.get("close", 0),
          "Volume": bar.get("volume", 0),
          "Adj Close": bar.get("adjustedClose", bar.get("close", 0)),
        })
    if not rows:
      return None
    df = pd.DataFrame(rows)
    df["date"] = pd.to_datetime(df["date"])
    return df
  except Exception:
    return None


def download_price_history(request: PriceDataRequest) -> pd.DataFrame:
  """
  Baixa histórico diário de preços. Usa Brapi se token fornecido; senão yfinance.
  """
  DATA_DIR.mkdir(exist_ok=True)
  if request.brapi_token:
    df = _download_via_brapi(request)
    if df is not None and not df.empty:
      cache_path = DATA_DIR / f"prices_{request.interval}.csv"
      df.to_csv(cache_path, index=False)
      return df
  start = _compute_start_date(request.period_years) if request.period_days is None else (
    datetime.now() - timedelta(days=request.period_days)
  )
  df = yf.download(
    tickers=request.tickers,
    start=start.strftime("%Y-%m-%d"),
    end=(datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d"),
    interval=request.interval,
    auto_adjust=False,
    progress=False,
  )

  # yfinance retorna multiindex quando há vários tickers; padronizamos o formato.
  if isinstance(df.columns, pd.MultiIndex):
    try:
      df = df.stack(level=1, future_stack=True).rename_axis(index=["Date", "ticker"]).reset_index()
    except TypeError:
      df = df.stack(level=1).rename_axis(index=["Date", "ticker"]).reset_index()
  else:
    # Um único ticker; adicionamos coluna ticker.
    ticker = request.tickers[0]
    df = df.reset_index()
    df["ticker"] = ticker

  # Normalizar nome da coluna de data
  if "Date" in df.columns:
    df = df.rename(columns={"Date": "date"})
  elif "Datetime" in df.columns:
    df = df.rename(columns={"Datetime": "date"})
  elif "index" in df.columns:
    df = df.rename(columns={"index": "date"})

  cache_path = DATA_DIR / f"prices_{request.interval}.csv"
  df.to_csv(cache_path, index=False)
  return df


def load_cached_prices(interval: str = "1d") -> pd.DataFrame | None:
  """
  Carrega o cache de preços, se existir.

  Retorna um DataFrame com colunas: date, ticker, Open, High, Low, Close, Adj Close, Volume.
  """
  cache_path = DATA_DIR / f"prices_{interval}.csv"
  if not cache_path.exists():
    return None
  return pd.read_csv(cache_path)


def select_top_assets(
  df: pd.DataFrame, candidate_tickers: Iterable[str], top_n: int
) -> List[str]:
  """
  Seleciona os ativos com melhor combinação de liquidez e performance recente.

  Critérios simples e didáticos:
  - Liquidez: volume médio dos últimos 3 meses.
  - Performance: retorno percentual dos últimos 6 meses.

  Retorna uma lista com os códigos dos top N ativos.
  """
  if df.empty:
    return list(candidate_tickers)[:top_n]

  df = df.copy()
  df["date"] = pd.to_datetime(df["date"])
  latest_date = df["date"].max()

  three_months_ago = latest_date - timedelta(days=90)
  six_months_ago = latest_date - timedelta(days=180)

  recent = df[df["date"] >= three_months_ago]
  recent_candidates = recent[recent["ticker"].isin(candidate_tickers)]

  liquidity = (
    recent_candidates.groupby("ticker")["Volume"].mean().rename("avg_volume")
  )

  recent6 = df[(df["date"] >= six_months_ago) & (df["ticker"].isin(candidate_tickers))]
  first_close = recent6.sort_values("date").groupby("ticker")["Close"].first()
  last_close = recent6.sort_values("date").groupby("ticker")["Close"].last()
  perf = ((last_close / first_close) - 1.0).rename("return_6m")

  ranking = (
    pd.concat([liquidity, perf], axis=1)
    .dropna()
    .sort_values(["return_6m", "avg_volume"], ascending=[False, False])
  )

  return ranking.head(top_n).index.tolist()

