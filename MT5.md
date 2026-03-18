# MetaTrader 5 (MT5) — XP Investimentos

A XP oferece **MetaTrader 5** gratuitamente para clientes, com APIs para automação de trading. O pacote Python `MetaTrader5` se conecta ao terminal e permite enviar ordens, consultar posições e obter cotações.

---

## Ativação do MT5 na XP

1. Acesse [xpi.com.br](https://www.xpi.com.br) e faça login
2. **FERRAMENTAS** → **ASSINATURAS DE FERRAMENTAS E SERVIÇOS**
3. Localize **MetaTrader 5** → **DOWNLOAD** → **ATIVAR**
4. A senha será enviada por e-mail

---

## Login no terminal MT5

| Campo   | Valor                          |
|---------|--------------------------------|
| **LOGIN**   | Número da sua conta na XP   |
| **SENHA**   | Enviada por e-mail pela XP |
| **SERVIDOR** | **XMPT5-PRD** (conta real) ou **XPMT5-DEMO** (demo) |

---

## Instalação

```bash
pip install MetaTrader5
```

**Requisito:** O terminal MT5 deve estar **instalado e aberto** na máquina. O Python se comunica com ele via IPC (não funciona em servidor remoto sem o terminal).

**macOS:** O MT5 para Mac existe (metatrader5.com); a integração Python pode exigir configuração adicional. Em Windows a instalação é mais direta.

---

## Uso no robô

O `Mt5Executor` implementa a interface `OrderExecutor`:

```python
from mt5_executor import Mt5Executor, create_mt5_executor

# Opção 1: variáveis de ambiente
# MT5_LOGIN, MT5_PASSWORD, MT5_SERVER (ex: XMPT5-DEMO)
executor = create_mt5_executor()

# Opção 2: parâmetros explícitos
executor = Mt5Executor(
    login=12345678,
    password="sua_senha",
    server="XMPT5-DEMO",  # ou XMPT5-PRD
)

executor._ensure_connected()
positions = executor.get_positions()
balance = executor.get_balance()
```

### Variáveis de ambiente

| Variável | Uso |
|----------|-----|
| `MT5_LOGIN` | Número da conta |
| `MT5_PASSWORD` | Senha do MT5 |
| `MT5_SERVER` | XMPT5-DEMO ou XMPT5-PRD |
| `MT5_TERMINAL_PATH` | Opcional. Caminho do terminal64.exe |

---

## O que pode ser negociado

- **Forex** (moedas)
- **Ações** (incluindo B3)
- **Futuros**

Para ações brasileiras, o símbolo no MT5 pode ser `PETR4`, `VALE3` etc. (conforme listado no Market Watch da XP).

---

## Documentação

- [MQL5 Python Integration](https://mql5.com/en/docs/python_metatrader5)
- [Pacote PyPI MetaTrader5](https://pypi.org/project/MetaTrader5/)
