# Docker — Robô de Trading

## Início rápido

```bash
# Build e subir
docker compose up --build

# Acesse o dashboard em: http://localhost:8501
```

## Comandos úteis

```bash
# Subir em segundo plano
docker compose up -d

# Ver logs
docker compose logs -f

# Parar
docker compose down
```

## Variáveis de ambiente

Crie um arquivo `.env` na raiz do projeto:

```
BRAPI_TOKEN=seu_token_brapi
```

Ou passe na linha de comando:

```bash
BRAPI_TOKEN=xxx docker compose up
```

## Limitações

- **MetaTrader5** não está disponível no container (Linux). O modo ao vivo (ordens reais) **não funciona** dentro do Docker.
- O container serve para: **dashboard**, configurações, Market Watch, histórico e análises.
- Para **ordens reais via MT5**, use o robô diretamente no **Windows** (fora do Docker).
