from __future__ import annotations

from typing import Literal

import numpy as np
import pandas as pd


def add_moving_averages(
  df: pd.DataFrame,
  window_fast: int,
  window_slow: int,
  price_col: str = "Close",
  ma_type: Literal["sma", "ema"] = "sma",
) -> pd.DataFrame:
  """
  Adiciona colunas de médias móveis (rápida e lenta) ao DataFrame.

  Em análise técnica, médias móveis são usadas para suavizar o preço e
  identificar a direção predominante da tendência. Quando a média rápida
  cruza acima da lenta, costuma-se interpretar como início de uma tendência
  de alta (sinal de compra); o oposto vale para venda.
  """
  df = df.copy()
  if ma_type == "sma":
    df[f"ma_{window_fast}"] = df[price_col].rolling(window_fast).mean()
    df[f"ma_{window_slow}"] = df[price_col].rolling(window_slow).mean()
  else:
    df[f"ma_{window_fast}"] = df[price_col].ewm(span=window_fast, adjust=False).mean()
    df[f"ma_{window_slow}"] = df[price_col].ewm(span=window_slow, adjust=False).mean()
  return df


def add_rsi(
  df: pd.DataFrame,
  period: int = 14,
  price_col: str = "Close",
) -> pd.DataFrame:
  """
  Calcula o RSI (Índice de Força Relativa) clássico.

  O RSI mede a velocidade e a magnitude dos movimentos de preço, variando
  entre 0 e 100. Valores abaixo de ~30 costumam indicar sobrevenda (preço
  caiu demais em pouco tempo), e acima de ~70, sobrecompra.
  """
  df = df.copy()
  delta = df[price_col].diff()
  gain = np.where(delta > 0, delta, 0.0)
  loss = np.where(delta < 0, -delta, 0.0)

  roll_up = pd.Series(gain, index=df.index).rolling(period).mean()
  roll_down = pd.Series(loss, index=df.index).rolling(period).mean()

  rs = roll_up / roll_down.replace(0, np.nan)
  rsi = 100.0 - (100.0 / (1.0 + rs))
  df[f"rsi_{period}"] = rsi
  return df


def add_macd(
  df: pd.DataFrame,
  fast: int = 12,
  slow: int = 26,
  signal: int = 9,
  price_col: str = "Close",
) -> pd.DataFrame:
  """
  Calcula o indicador MACD (Moving Average Convergence Divergence).

  O MACD compara duas médias exponenciais (rápida e lenta) para medir
  força da tendência. A linha de sinal (outra média da linha MACD) é
  usada para gerar sinais de compra/venda quando há cruzamentos.
  """
  df = df.copy()
  ema_fast = df[price_col].ewm(span=fast, adjust=False).mean()
  ema_slow = df[price_col].ewm(span=slow, adjust=False).mean()
  macd_line = ema_fast - ema_slow
  signal_line = macd_line.ewm(span=signal, adjust=False).mean()
  hist = macd_line - signal_line

  df["macd"] = macd_line
  df["macd_signal"] = signal_line
  df["macd_hist"] = hist
  return df


def add_bollinger_bands(
  df: pd.DataFrame,
  period: int = 20,
  num_std: float = 2.0,
  price_col: str = "Close",
) -> pd.DataFrame:
  """
  Adiciona Bandas de Bollinger ao DataFrame.

  As Bandas de Bollinger usam uma média móvel central e duas bandas
  superior/inferior distantes um certo número de desvios-padrão. Quando
  o preço encosta ou ultrapassa as bandas, costuma-se interpretar como
  possível exagero (o que pode gerar oportunidades de reversão).
  """
  df = df.copy()
  ma = df[price_col].rolling(period).mean()
  std = df[price_col].rolling(period).std()

  df[f"bb_mid_{period}"] = ma
  df[f"bb_upper_{period}"] = ma + num_std * std
  df[f"bb_lower_{period}"] = ma - num_std * std
  return df


def add_atr(
  df: pd.DataFrame,
  period: int = 14,
) -> pd.DataFrame:
  """
  Calcula o ATR (Average True Range), uma medida de volatilidade.

  Volatilidade mais alta significa que o preço se movimenta mais dentro
  de cada candle, o que impacta diretamente onde colocar stops e o tamanho
  da posição para respeitar o risco máximo por trade.
  """
  df = df.copy()
  high_low = df["High"] - df["Low"]
  high_close = (df["High"] - df["Close"].shift(1)).abs()
  low_close = (df["Low"] - df["Close"].shift(1)).abs()

  tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
  atr = tr.rolling(period).mean()
  df[f"atr_{period}"] = atr
  return df

