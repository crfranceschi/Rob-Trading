# APIs para Acesso à Conta XP Investimentos

Este documento resume as opções disponíveis para integrar o robô de trading com sua conta XP.

---

## Resumo Executivo

| Objetivo            | API/Provedor | Viabilidade PF | Custo                     |
|---------------------|--------------|----------------|---------------------------|
| **Ler posição/saldo** | Pluggy       | ✅ Sim         | Plano gratuito/sob demanda |
| **Ler posição/saldo** | Belvo        | ✅ Sim         | Sob demanda               |
| **Ler posição/saldo** | Open Finance direto | ❌ Complexo | Requer ser Receptora (instituição) |
| **Enviar ordens**     | Cedro        | Parceria       | Contrato comercial        |
| **Enviar ordens**     | Plataformas XP | ✅ Sim       | Incluso (Profit, Tradezone) |

---

## 1. Leitura de dados (posição, saldo, investimentos)

### 1.1 Pluggy (recomendado para PF)

**O que é:** Agregador Open Finance que permite conectar contas de investimento (XP, Clear, Itaú, Nubank etc.) e consumir dados via API.

**Cobertura XP:** XP Banking (conector 602) tem cobertura completa para:
- Ações (STOCK)
- ETFs
- FIIs (REAL_ESTATE_FUND)
- BDRs
- Renda fixa (CDB, LCI, LCA, Tesouro etc.)
- Fundos

**Fluxo:**
1. Cadastrar em [dashboard.pluggy.ai](https://dashboard.pluggy.ai) e obter `clientId` + `clientSecret`.
2. Usar o **Pluggy Connect Widget** para o usuário autorizar a conexão com a XP.
3. Após a conexão, receber um `itemId`.
4. Usar a API para: `GET /investments?itemId={itemId}` → lista de investimentos com saldo, quantidade, ticker.

**Limitação:** Dados com defasagem (D-1 ou D-2, conforme Open Finance). Não é tempo real.

**Documentação:** [docs.pluggy.ai](https://docs.pluggy.ai)

---

### 1.2 Belvo

**O que é:** Outro agregador Open Finance com API para investimentos no Brasil.

**Funcionalidades:** Contas, transações, investimentos, rendimentos.

**Documentação:** [developers.belvo.com](https://developers.belvo.com)

---

### 1.3 Open Finance Brasil (nativo)

**APIs DC Investimentos - Renda Variável** (variable-incomes):

- `GET /investments` — lista de investimentos
- `GET /investments/{investmentId}` — detalhe
- `GET /investments/{investmentId}/balances` — posição
- `GET /investments/{investmentId}/transactions` — movimentações
- `GET /broker-notes/{brokerNoteId}` — nota de corretagem

**Requisitos para uso direto:**
- Ser uma **Receptora de Dados** no ecossistema Open Finance.
- Receptora = instituição financeira, instituição de pagamento ou autorizada pelo Banco Central.
- Pessoa física não pode se cadastrar como Receptora.

**Conclusão:** Para investidor PF, use Pluggy ou Belvo em vez do Open Finance direto.

---

## 2. Execução de ordens

### 2.1 Cedro Technologies

- API de trading para envio de ordens à B3.
- Usada pela XP (Fast Trade) e outras corretoras.
- Parceria XP: [cedrotech.com/blog/api-webservice-xp-investimentos](https://www.cedrotech.com/blog/api-webservice-xp-investimentos/)
- Acesso via **contrato comercial** com a Cedro.
- Documentação: [docs.cedrotech.com](https://docs.cedrotech.com)
- **Implementado:** `cedro_client.py` — SignIn, cotações (market data). Envio de ordens requer specs de parceiro (ver `CEDRO.md`).

### 2.2 MetaTrader 5 (MT5) — implementado

- **MT5** — XP oferece MT5 gratuitamente. O pacote Python `MetaTrader5` permite automação.
- **Implementado:** `mt5_executor.py` — `Mt5Executor` implementa `OrderExecutor`.
- **Servidores XP:** XMPT5-PRD (real), XMPT5-DEMO (demo).
- **Requisito:** Terminal MT5 instalado e aberto. Consulte `MT5.md`.

### 2.3 Outras plataformas da XP

- **Profit Pro / Profit Trader Clear** — robôs rodam dentro da plataforma.
- **Nelogica** — plataforma de automação.
- **Tradezone** — ambiente de trading da XP.

Ordens via MT5 são enviadas pelo terminal; não há API REST direta do investidor para a XP.

---

## 3. Recomendações práticas

### Cenário A: Apenas ler posição/saldo da XP para o robô

1. Criar conta na Pluggy e configurar `clientId` + `clientSecret`.
2. Implementar fluxo de conexão (widget) para obter `itemId` da conta XP.
3. Usar `pluggy_client.py` (implementado neste projeto) para buscar investimentos e calcular saldo/patrimônio.
4. Os dados podem alimentar o robô para exibir posição real (com defasagem D-1).

### Cenário B: Executar ordens automaticamente

1. **Opção 1:** Usar plataforma da XP (Profit, MetaTrader, Nelogica) e rodar robô dentro dela.
2. **Opção 2:** Contratar Cedro e integrar a API de execução no `XpApiExecutor`.

### Cenário C: Híbrido (leitura Pluggy + execução manual)

- Robô lê posição real via Pluggy.
- Gera sinais de compra/venda.
- Usuário executa manualmente no app ou Home Broker da XP.

---

## 4. Referências

| Recurso | URL |
|---------|-----|
| Pluggy Dashboard | https://dashboard.pluggy.ai |
| Pluggy Docs | https://docs.pluggy.ai |
| Investimentos Open Finance Coverage | https://docs.pluggy.ai/docs/investments-open-finance-coverage |
| Cedro | https://www.cedrotech.com/solucoes/apis-cedro |
| Open Finance Brasil – Renda Variável | https://github.com/OpenBanking-Brasil/openapi (swagger variable-incomes) |
| Open Finance – Área do Desenvolvedor | https://openbanking-brasil.github.io/areadesenvolvedor/ |
