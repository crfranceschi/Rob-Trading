# Integração com XP Investimentos — Guia e requisitos

## Situação atual

O robô opera em **modo simulação** por padrão. Para ordens reais na XP:

- **MetaTrader 5:** use `Mt5Executor` — XP oferece MT5 com API Python. Terminal MT5 deve estar aberto. Veja `MT5.md` e `CONTA.md` (como informar a conta).
- **Cedro/Open Finance:** `XpApiExecutor` e Cedro são stubs até obtenção de credenciais.

---

## Leitura de posição/saldo (Pluggy) — Disponível para PF

Para **ler** posições e saldo da conta XP (sem enviar ordens), use a **Pluggy** — agregador Open Finance que conecta à XP e expõe dados via API.

| Item | Detalhe |
|------|---------|
| Cadastro | [dashboard.pluggy.ai](https://dashboard.pluggy.ai) |
| Documentação | [docs.pluggy.ai](https://docs.pluggy.ai) |
| Cobertura XP | Ações, ETFs, FIIs, renda fixa, fundos |
| Implementação | `pluggy_client.py` neste projeto |

**Fluxo:** 1) Obter `clientId` e `clientSecret` no dashboard; 2) Usuário conecta XP via Pluggy Connect Widget; 3) Usar `itemId` para chamar `get_positions_for_robot()` ou `get_equity_positions()`.

**Variáveis de ambiente:** `PLUGGY_CLIENT_ID`, `PLUGGY_CLIENT_SECRET`, `PLUGGY_ITEM_ID`.

**Limitação:** Dados com defasagem D-1 ou D-2 (não tempo real). Consulte `APIS_XP_OPCOES.md` para visão geral de todas as APIs.

---

## O que é necessário para conectar à XP

### 1. Acesso à API de execução de ordens

A XP usa parceiros para trading programático. As principais opções:

| Caminho | Descrição | Acesso |
|--------|-----------|--------|
| **Cedro Technologies** | API REST para envio de ordens à B3. Usada pela XP no Fast Trade. | Parceria/comercial com Cedro (cedrotech.com) |
| **Developer Portal XP** (developer.xpinc.com) | APIs de Open Finance (dados, consentimentos). **Não** envia ordens de ações. | Cadastro como parceiro |
| **MetaTrader 5** | XP oferece MT5. API Python para automação. **Implementado:** `mt5_executor.py` | Cliente XP + terminal MT5 aberto |
| **Plataformas XP** (Tradezone, Nelogica) | Robôs rodam dentro da plataforma. | Cliente XP com conta ativa |

### 2. Informações que você precisará fornecer (quando tiver API)

| Informação | Uso |
|------------|-----|
| **Client ID / Consumer Key** | Identificação da aplicação na API |
| **Client Secret / Consumer Secret** | Autenticação |
| **Certificado digital** (em alguns casos) | mTLS para APIs Open Finance |
| **Token de acesso** (OAuth) | Autorização para acessar sua conta |
| **Conta / Número da conta** | Identificação da conta na corretora |

### 3. Para Cedro (exemplo)

- Parceria XP: [cedrotech.com/blog/api-webservice-xp-investimentos](https://www.cedrotech.com/blog/api-webservice-xp-investimentos/)
- Credenciais fornecidas pela Cedro após contratação
- Cliente implementado: `cedro_client.py` (SignIn, cotações). Ordens requerem specs de parceiro.
- Documentação: [docs.cedrotech.com](https://docs.cedrotech.com) | Detalhes: `CEDRO.md`
- Contato: +55 34 3239-0003 | [cedrotech.com/contato/apis-cedro](https://cedrotech.com/contato/apis-cedro/)

---

## Configuração preparatória no robô

O arquivo `config.yaml` pode ter uma seção `xp` para quando você tiver credenciais. **Não preencha dados reais até ter acesso à API.**

```yaml
# config.yaml — seção XP (NÃO preencher sem credenciais válidas)
xp:
  enabled: false          # true somente quando API estiver configurada
  api_provider: cedro     # cedro | xp_openfinance
  base_url: ""           # URL base da API (ex.: https://api.cedrotech.com)
  client_id: ""          # Preencher quando tiver
  client_secret: ""      # Usar variável XP_CLIENT_SECRET no ambiente
```

**Importante:** mantenha segredos em variáveis de ambiente (ex.: `XP_CLIENT_SECRET`), nunca no `config.yaml` versionado.

---

## Recomendações para testes com R$ 500

### Antes de operar com dinheiro real

1. **Validar em simulação**  
   Rode o robô em paper trading com R$ 500 virtuais por pelo menos algumas semanas para avaliar desempenho e estabilidade.

2. **Verificar adequação do capital**  
   Com R$ 500, cada operação (ex.: 1–2% do capital) será de R$ 5–10. A B3 opera em lotes (ex.: 100 ações para fracionário), e muitas ações têm preço acima de R$ 10 — com pouco capital pode não haver quantidade mínima viável. Considere aumentar "Máx. % do capital por trade" (ex.: 10–20%) para testes com R$ 500, ou usar capital maior quando for ao real.

3. **Entender a API disponível**  
   Entre em contato com:
   - **XP Investimentos**: verificar se há API para investidor pessoa física
   - **Cedro Technologies**: consultar condições para uso da API de trading

### Enquanto não houver API

- Use o robô para gerar **sinais** (comprar/vender quais ativos).
- Execute as ordens **manualmente** no app ou Home Broker da XP.
- Isso permite testar a lógica do robô sem depender de integração técnica.

---

## Próximos passos para integração automática

1. **Contratar/acessar API**  
   Verificar com XP ou Cedro como obter credenciais e documentação.

2. **Implementar o executor real**  
   Com as credenciais e documentação em mãos, o `XpApiExecutor` pode ser implementado de fato para envio de ordens reais.

3. **Testes em homologação**  
   Usar ambiente de teste/sandbox da corretora antes de usar conta real.

4. **Começar com valores baixos**  
   Iniciar com R$ 100–200 reais após validar em paper e em homologação.

---

## Resumo

| Item | Status |
|------|--------|
| Robô preparado para config XP | Sim (seção no config) |
| Executor real implementado | Não (apenas stub) |
| Credenciais XP/Cedro | Você precisa obter junto à XP/Cedro |
| Uso recomendado hoje | Simulação + sinais manuais |

Para avançar com ordens reais automáticas, o primeiro passo é obter acesso à API (via XP ou Cedro) e, em seguida, implementar e testar o executor de ordens dentro do robô.
