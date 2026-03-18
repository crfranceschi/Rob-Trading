# Conta de origem dos recursos

Este documento explica **como informar a conta** de onde sairão os recursos para trading.

---

## Onde configurar

### 1. Pelo Dashboard (recomendado)

1. Abra o **Dashboard** (`python -m streamlit run dashboard.py`)
2. Vá em **Configurações**
3. Expanda **"Conta de origem dos recursos"**
4. Escolha:
   - **Simulação** — capital fictício (nenhuma ordem real)
   - **MetaTrader 5** — conta XP real

### 2. Pelo arquivo config.yaml

Edite `config.yaml` (copie de `config.example.yaml` se não existir):

```yaml
executor:
  type: simulation   # ou mt5

# Para simulação
general:
  initial_capital: 5000.0   # valor fictício em R$

# Para MT5 (conta XP)
mt5:
  enabled: true
  login: "12345678"         # número da sua conta XP
  server: "XMPT5-DEMO"      # ou XMPT5-PRD para conta real
```

---

## Simulação (paper trading)

| Campo | Onde | Descrição |
|-------|------|-----------|
| **Capital inicial** | Configurações → Conta | Valor fictício em R$. Ex.: 500, 5000, 100000 |
| **Origem** | — | Recursos virtuais. Nenhuma ordem real é enviada. |

---

## MetaTrader 5 (conta XP real)

| Campo | Onde | Descrição |
|-------|------|-----------|
| **Número da conta** | Configurações → Conta → Número da conta XP | O mesmo número usado no app XP e no login do MT5 |
| **Servidor** | Configurações → Conta → Servidor | XMPT5-DEMO (demo) ou XMPT5-PRD (conta real) |
| **Senha** | Variável de ambiente `MT5_PASSWORD` | **Não** coloque no config. Use: `export MT5_PASSWORD="sua_senha"` |

### Variáveis de ambiente (recomendado para senha)

```bash
export MT5_LOGIN=12345678          # opcional se preencher no config
export MT5_PASSWORD="sua_senha"    # obrigatório para login via Python
export MT5_SERVER=XMPT5-DEMO       # opcional, default é DEMO
```

### Pré-requisitos

1. Terminal **MetaTrader 5** instalado e **aberto**
2. Conta XP com MT5 ativado (veja `MT5.md`)
3. Pacote: `pip install MetaTrader5`

---

## Pluggy (apenas leitura)

Se quiser **ler** posição e saldo da conta XP (sem enviar ordens), use Pluggy:

- **item_id**: UUID que representa a conexão com sua conta XP
- Obtido após conectar a XP via Pluggy Connect Widget
- Variáveis: `PLUGGY_CLIENT_ID`, `PLUGGY_CLIENT_SECRET`, `PLUGGY_ITEM_ID`

Consulte `INTEGRACAO_XP.md` e `APIS_XP_OPCOES.md`.

---

## Resumo

| Modo | Origem dos recursos | Onde informar a conta |
|------|---------------------|----------------------|
| **Simulação** | Capital fictício | Configurações → Capital inicial |
| **MT5** | Conta XP | Configurações → Número da conta + servidor. Senha em `MT5_PASSWORD` |
| **Pluggy** | Leitura da XP | `PLUGGY_ITEM_ID` (representa a conta conectada) |
