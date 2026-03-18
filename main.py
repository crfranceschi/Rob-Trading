from __future__ import annotations

import argparse
from pathlib import Path

import yaml

from logging_config import setup_logging

PROJECT_ROOT = Path(__file__).parent
setup_logging()


def load_config() -> dict:
  """
  Carrega o arquivo config.yaml da raiz do projeto.

  Mantemos a configuração em YAML para que seja simples para o investidor
  iniciante ajustar parâmetros como capital inicial, limites de risco e
  estratégias ativas.
  """
  config_path = PROJECT_ROOT / "config.yaml"
  with config_path.open("r", encoding="utf-8") as f:
    return yaml.safe_load(f)


def cmd_backtest(args: argparse.Namespace) -> None:
  """
  Executa um backtest simples de demonstração.

  Nesta primeira versão, chamaremos uma função de demonstração no módulo
  backtester para que o usuário veja resultados práticos logo ao instalar.
  """
  from backtester import run_example_backtest

  config = load_config()
  result = run_example_backtest(config=config, strategy_name=args.strategy)
  if "error" in result:
    print(f"Erro: {result['error']}")
    return
  m = result.get("metrics", {})
  print(f"\nBacktest concluído ({args.strategy}):")
  print(f"  Retorno total: {m.get('total_return', 0)*100:.2f}%")
  print(f"  Sharpe: {m.get('sharpe', 0):.2f}")
  print(f"  Max drawdown: {m.get('max_drawdown', 0)*100:.2f}%")


def cmd_simulate(args: argparse.Namespace) -> None:
  """
  Modo simulação desativado. Use: python main.py live
  """
  print("Modo simulação foi desativado. Use: python main.py live")


def cmd_live(args: argparse.Namespace) -> None:
  """
  Roda o robô em modo real: envia ordens reais via MT5.
  Configure conta XP em Configurações e tenha o MetaTrader 5 aberto e logado.
  """
  from trading_engine import run_live

  config = load_config()
  result = run_live(config=config)
  if "error" in result:
    print(f"Erro: {result['error']}")
    return
  print(f"\nExecução ao vivo (conta XP):")
  print(f"  Patrimônio: R$ {result.get('equity', 0):,.2f}")
  print(f"  Ordens enviadas: {len(result.get('orders_placed', []))}")
  for o in result.get("orders_placed", []):
    print(f"    - {o['side']} {o['qty']} {o['ticker']} @ R$ {o['price']:.2f}")
  for c in result.get("closed", []):
    print(f"  Fechado: {c['ticker']} ({c.get('reason', '')}) — P&L: {c.get('pnl_pct', 0):+.2f}%")


def cmd_dashboard(args: argparse.Namespace) -> None:
  """
  Inicia o dashboard Streamlit.
  """
  import subprocess
  import sys
  subprocess.run(
    [sys.executable, "-m", "streamlit", "run", str(PROJECT_ROOT / "dashboard.py")],
    cwd=str(PROJECT_ROOT),
    check=False,
  )


def build_parser() -> argparse.ArgumentParser:
  parser = argparse.ArgumentParser(
    description=(
      "Robô de trading — conta XP (MetaTrader 5), modo real."
    )
  )

  subparsers = parser.add_subparsers(dest="command", required=True)

  backtest = subparsers.add_parser(
    "backtest", help="Roda um backtest de exemplo ou de um período/estratégia específica."
  )
  backtest.add_argument(
    "--strategy",
    type=str,
    default="momentum",
    help="Nome da estratégia a ser usada no backtest (ex.: momentum, mean_reversion, hybrid).",
  )
  backtest.set_defaults(func=cmd_backtest)

  simulate = subparsers.add_parser(
    "simulate", help="Roda o robô em modo simulado (paper trading)."
  )
  simulate.add_argument(
    "--days",
    type=int,
    default=60,
    help="Número de dias históricos a simular em sequência (timeframe diário).",
  )
  simulate.set_defaults(func=cmd_simulate)

  live = subparsers.add_parser(
    "live", help="Roda o robô em modo real (ordens via MT5). MetaTrader 5 deve estar aberto."
  )
  live.set_defaults(func=cmd_live)

  dashboard = subparsers.add_parser(
    "dashboard", help="Mostra instruções para iniciar o dashboard Streamlit."
  )
  dashboard.set_defaults(func=cmd_dashboard)

  return parser


def main() -> None:
  parser = build_parser()
  args = parser.parse_args()
  args.func(args)


if __name__ == "__main__":
  main()

