# Relatório de Segurança e Proteção — Robô de Trading

## Resumo executivo

O robô foi revisado para garantir **nenhuma vulnerabilidade de segurança** e **nenhum consumo descontrolado de capital**. Ele opera **exclusivamente em modo simulação** e não envia ordens reais. Integração futura com XP/mercado requer mudanças explícitas no código.

---

## Comparativo com as 3 melhores soluções de mercado

| Critério | MetaTrader 5 | TradingView (Alerts) | Plataformas Algo (Cedro, etc.) | **Este robô** |
|----------|--------------|----------------------|--------------------------------|---------------|
| **Modo simulação obrigatório** | Conta demo separada | Sim | Sandbox/paper primeiro | Sim — forçado |
| **Stop-loss por operação** | Sim | Sim | Sim | Sim |
| **Take-profit (razão R:R)** | Sim | Sim | Sim | Sim |
| **Perda diária máxima** | Manual/EA | Limitado | Sim | Sim |
| **Drawdown máximo** | Manual | Limitado | Sim | Sim |
| **Limite de ordens/dia** | Via EA | Limitado | Sim | Sim (20 padrão) |
| **Limite % capital por trade** | Via EA | Sim | Sim | Sim |
| **Validação de ordens** | Plataforma | Plataforma | Plataforma | Sim (qty, preço, ticker) |
| **Circuit breaker (falhas API)** | N/A | N/A | Sim | Pendente* |
| **Credenciais** | Criptografadas | OAuth | OAuth/API key | Preferir env var |
| **Modo real bloqueado** | Conta demo | Plano | Config | Sim — código rejeita |

*Circuit breaker pode ser adicionado em futuras versões.

---

## Proteções implementadas

### 1. Modo simulação obrigatório
- `config.yaml` exige `mode: simulation`
- Se `mode != "simulation"`, o robô retorna erro e não executa
- `XpApiExecutor` é um **stub** que lança `NotImplementedError` — impossível enviar ordens reais

### 2. Gestão de risco
- **Stop-loss:** limite de perda por trade (ex.: 2–3%)
- **Take-profit:** alvo em múltiplos do risco (ex.: 2:1)
- **Perda diária:** ao atingir X% do capital, pausa no dia
- **Drawdown máximo:** ao atingir queda de X% do pico, para o robô
- **Max ordens/dia:** limita novas compras (padrão: 20)
- **Max capital por trade:** limita exposição por operação (ex.: 1–2%)

### 3. Validação de ordens (order_execution.py)
- Ticker: não vazio, string, máx. 20 caracteres
- Quantidade: entre 1 e 1.000.000
- Preço: positivo e até 1.000.000

### 4. Credenciais
- **BRAPI_TOKEN** em variável de ambiente tem prioridade sobre config
- `config.yaml` no `.gitignore` — evita commit de token
- `config.example.yaml` sem segredos para referência

### 5. Cálculo correto do PnL diário
- Perda diária agora usa a variação real do dia (equity atual − equity anterior)
- Antes era fixo em 0, o que desativava o limite

---

## Integração futura com XP / mercado real

Se no futuro for implementada integração com XP ou outra corretora:

1. **Exigir confirmação explícita** para ativar modo real (ex.: flag `ENABLE_REAL_TRADING=1` + aceite de risco)
2. **Validar `mode`** antes de instanciar executor real
3. **Usar OAuth/API key** da XP, nunca credenciais em texto plano
4. **Circuit breaker** após N falhas consecutivas de API
5. **Limite diário em valor absoluto** (ex.: R$ X máx. por dia)
6. **Logs de auditoria** de todas as ordens enviadas

---

## Checklist de segurança antes de conectar ao mercado

- [ ] `mode: simulation` em config
- [ ] Token/certificado em variável de ambiente, não em arquivo
- [ ] Perda diária e drawdown configurados
- [ ] Max ordens por dia definido
- [ ] Backtest e simulação validados
- [ ] Documentação da API da corretora lida
- [ ] Aceite explícito de riscos

---

## Arquivos modificados nesta revisão

- `trading_engine.py` — validação de modo, PnL diário correto, max ordens
- `risk_management.py` — `max_orders_per_day`
- `order_execution.py` — validações em `place_order`
- `config.yaml` — `max_orders_per_day`
- `dashboard.py` — slider max ordens, prioridade env para token
- `.gitignore` — config.yaml, .env
- `config.example.yaml` — template sem segredos
- `SEGURANCA.md` — este documento
