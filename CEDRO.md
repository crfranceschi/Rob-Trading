# Cedro Technologies — Integração com XP Investimentos

A [Cedro Technologies](https://www.cedrotech.com/) firmou parceria com a XP Investimentos para fornecer API e Webservice de trading programático. Veja o artigo: [API e Webservice na XP Investimentos](https://www.cedrotech.com/blog/api-webservice-xp-investimentos/).

---

## O que a Cedro oferece

| Serviço | Descrição | Acesso |
|---------|-----------|--------|
| **API Trading** | Envio de ordens, cancelamento, consulta, posição, saldo | Contrato comercial |
| **Market Data** | Cotações em tempo real (ações, moedas) | Credenciais Cedro/Corretora |
| **OMS** | Order Management System plugado à XP | Incluso no contrato Trading |

---

## Endpoints documentados publicamente

### 1. Autenticação (SignIn)

```
POST https://webfeeder.cedrotech.com/SignIn?login=USER&password=PASS
```

- Retorno: `"true"` ou `"false"` (JSON)
- Cookie `JSessionId` deve ser enviado em todas as chamadas subsequentes
- Doc: [docs.cedrotech.com/reference/post_signin-4](https://docs.cedrotech.com/reference/post_signin-4)

### 2. Cotações de ações

```
GET https://webfeeder.cedrotech.com/services/quotes/quote/{symbol1}/{symbol2}/...
```

- Exemplo: `/services/quotes/quote/vale3/petr4`
- Retorno: JSON com lastTrade, open, high, low, previous, volume, etc.

### 3. Cotações de moedas

```
GET https://webfeeder.cedrotech.com/services/quotes-money/quote/{symbol1}/...
```

- Exemplo: `/services/quotes-money/quote/dolcm/eurcm`

---

## Endpoints de Trading (restritos a parceiros)

Os endpoints para **envio de ordens**, **cancelamento**, **consulta de ordens**, **posição** e **saldo** não estão documentados publicamente. São fornecidos após contratação, conforme [API Trading](https://www.cedrotech.com/apis/api-trading/).

---

## Implementação no projeto

O arquivo `cedro_client.py` implementa:

- `sign_in(login, password)` — autenticação
- `get_quotes(symbols)` — cotações de ações
- `get_currencies(symbols)` — cotações de moedas
- `place_order`, `cancel_order`, `get_orders`, etc. — **stubs** (raise NotImplementedError até ter specs de parceiro)

### Variáveis de ambiente

| Variável | Uso |
|----------|-----|
| `CEDRO_LOGIN` | Usuário (fornecido pela Cedro ou corretora parceira) |
| `CEDRO_PASSWORD` | Senha |
| `CEDRO_BASE_URL` | Opcional. Default: https://webfeeder.cedrotech.com |

---

## Como obter acesso

1. **Market Data (cotações):** Entre em contato com a Cedro ou com sua corretora (XP) que já tenha parceria.
2. **Trading (ordens):** Contrate a [API Trading](https://www.cedrotech.com/apis/api-trading/). A Cedro orienta na integração e na escolha das APIs.

**Contato Cedro:**
- Site: [cedrotech.com/contato/apis-cedro](https://cedrotech.com/contato/apis-cedro/)
- WhatsApp: +55 34 3239-0003
- E-mail: contato@cedrotech.com

---

## Referências

| Recurso | URL |
|---------|-----|
| Blog parceria XP | https://www.cedrotech.com/blog/api-webservice-xp-investimentos/ |
| API Trading | https://www.cedrotech.com/apis/api-trading/ |
| Documentação | https://docs.cedrotech.com |
| Python client (quotes) | https://github.com/pgrangeiro/python-cedro-client |
