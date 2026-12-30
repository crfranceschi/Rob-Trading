# J.A.R.V.I.S. — Assistente Pessoal de Voz

Assistente pessoal estilo "Jarvis" que roda **direto no navegador**, com comando de voz, cérebro (API do Claude) e um **Second Brain** visual (grafo neural animado) que guarda metas/projetos e personaliza as respostas.

Em cima disso, 4 módulos integrados: **Agenda** (agendas Google numa timeline única), **E-mails** (lê e tria contas IMAP em AÇÃO / INFO / RUÍDO), **Notícias** (manchetes por assunto) e **Morning Digest** (briefing falado do dia: agenda + e-mails de ação + notícias + clima).

## Arquivos

- `jarvis.html` — o app inteiro (abre com dois cliques no navegador). HTML + CSS + JS puro, zero dependências.
- `server.js` — a "antena": servidor Node puro (zero `npm install`) que busca agenda, e-mails e notícias driblando o bloqueio de CORS do navegador. Escuta só em `127.0.0.1:4242`.

## Como usar

1. Terminal na pasta: `node server.js` (deixe aberto — é a antena).
2. Abra o `jarvis.html` com dois cliques (de preferência no **Chrome**).
3. Cole sua **API key da Anthropic** (console.anthropic.com) no campo do topo e permita o **microfone**.
4. Clique em **► ATIVAR SISTEMA** e diga **"Jarvis, bom dia"**.
5. No **⚙**: cole os links **iCal** das agendas e as **senhas de app** dos e-mails.

> Sem a antena ligada, o Jarvis continua funcionando (voz, chat, Second Brain); só os painéis de Agenda/E-mails/Notícias avisam que a antena está offline.

## Comandos de voz

- "Jarvis, minha agenda" · "próximo compromisso" · "agenda da semana"
- "Jarvis, meus e-mails" · "tem e-mail importante?"
- "Jarvis, notícias" · "notícias de {assunto}"
- "Jarvis, bom dia" (dispara o Morning Digest)
- "Jarvis, atualizar e-mails / notícias"

## Privacidade

Chave da API, links iCal secretos e senhas de app ficam **só no seu navegador** (localStorage). As senhas viajam apenas até a antena local e o seu provedor de e-mail — nunca para a IA. A antena nunca registra credenciais nos logs.
