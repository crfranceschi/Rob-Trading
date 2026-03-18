# Robô de Trading XP – Modo Simulado (Paper Trading)

Projeto educacional de robô de trading em Python, focado no investidor pessoa física brasileiro que tem conta na XP Investimentos e deseja começar em **modo 100% simulado**, sem arriscar dinheiro real.

## Avisos de Risco

- **NÃO é recomendação de investimento.** Use por sua conta e risco.
- O software é fornecido "como está", para fins educacionais.
- A regulação da CVM e a política da XP devem ser observadas antes de qualquer integração real.
- Teste exaustivamente em simulação antes de considerar operar com dinheiro real.
- Para ativar integração real com XP (`xp_live`): leia a documentação em [developer.xpinc.com](https://developer.xpinc.com), configure credenciais, aceite os termos e realize testes prévios em simulação.

## Instalação

```bash
pip3 install -r requirements.txt
```
*No macOS, use `pip3` se `pip` não existir. Você pode também usar um ambiente virtual:*
```bash
python3 -m venv venv
source venv/bin/activate   # macOS/Linux
pip install -r requirements.txt
```

## Uso

### Backtest (demonstração)
```bash
python3 main.py backtest
python3 main.py backtest --strategy momentum
python3 main.py backtest --strategy mean_reversion
```

### Simulação (paper trading)
```bash
python3 main.py simulate
python3 main.py simulate --days 90
```

### Dashboard
```bash
python3 -m streamlit run dashboard.py
# ou:
python3 main.py dashboard
```

## Estrutura do Projeto

- `config.yaml` – Parâmetros (modo, risco, estratégias, ativos)
- `data_fetch.py` – Coleta de dados (yfinance)
- `indicators.py` – Indicadores técnicos (RSI, MACD, Bollinger, ATR)
- `risk_management.py` – Gestão de risco
- `order_execution.py` – Paper trading e stub XP
- `strategies/` – Estratégias (momentum, mean reversion, hybrid)
- `trading_engine.py` – Engine principal
- `backtester.py` – Backtesting
- `memory_learning.py` – Memória e aprendizado incremental
- `context_macro.py` – Notícias e commodities
- `dashboard.py` – Interface Streamlit

## Configuração

Edite `config.yaml` para ajustar:
- Capital inicial
- Limites de risco (perda diária, drawdown, stop-loss)
- Estratégias ativas
- Ativos monitorados (B3 e globais)

## Testes

```bash
python3 -m pytest tests/ -v
```
