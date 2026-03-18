# MetaTrader 5 no Mac — Limitações e alternativas

## Por que não funciona?

O **MetaTrader 5** (app) roda no Mac via Wine. Porém o **pacote Python `MetaTrader5`** que o robô usa para enviar ordens **não tem versão para macOS** — ele só existe para Windows.

Resultado: o MT5 que você abre no Mac **não** pode ser controlado pelo Python nativamente.

---

## Opções para operar no Mac

### 1. **Windows em máquina virtual (recomendado)**

1. Instale **Parallels** ou **VMware Fusion** no Mac.
2. Crie uma VM com **Windows**.
3. Dentro da VM: instale o MetaTrader 5 e faça login na conta XP.
4. Rode o robô na VM: `python main.py live` ou use o dashboard.

O pacote `MetaTrader5` funciona normalmente no Windows dentro da VM.

### 2. **PC com Windows**

Use um computador com Windows, instale o MT5 e o robô, e rode tudo lá.

### 3. **SiliconMetaTrader5 (avançado)**

Projeto que roda MT5 dentro de **Docker** (emulação x86) e permite uso via Python no Mac.

- Requer: Homebrew, Colima, Docker, QEMU
- MT5 roda **dentro do container**, não o app do Mac
- É necessário fazer login na conta XP dentro do MT5 do Docker

Documentação: [github.com/buiscimen/siliconmetatrader5](https://github.com/buiscimen/siliconmetatrader5)

---

## O que você pode fazer no Mac hoje

- Configurar o robô (dashboard, estratégias, conta XP)
- Rodar simulações históricas (backtest) e análises
- Usar o dashboard para acompanhar dados

**Envio de ordens reais** só funciona em Windows ou na solução Docker (SiliconMetaTrader5).
