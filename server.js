/* ═══════════════════════════════════════════════════════════════════════
   ⚡ ANTENA DO JARVIS — server.js
   Node puro (http, https, tls). Zero dependências. Zero npm install.
   Escuta SOMENTE em 127.0.0.1:4242 — existe só para o SEU navegador.

   Faz três coisas:
     • GET  /ping          → o Jarvis descobre se a antena está online
     • GET  /proxy?url=... → busca agenda (iCal) e notícias (RSS) liberando CORS
     • POST /emails        → conecta no IMAP (SSL 993) e devolve os e-mails

   Segurança:
     • Allowlist de domínios no /proxy (só calendar.google.com e news.google.com)
     • Allowlist de hosts IMAP no /emails
     • BODY.PEEK no IMAP → NUNCA marca e-mail como lido
     • Senhas e links secretos JAMAIS são logados (mascarados)
   ═══════════════════════════════════════════════════════════════════════ */

'use strict';

const http  = require('http');
const https = require('https');
const tls   = require('tls');
const { URL } = require('url');

const PORTA = 4242;
const HOST_LOCAL = '127.0.0.1';

// ── Allowlists ─────────────────────────────────────────────────────────
const PROXY_ALLOW = new Set(['calendar.google.com', 'news.google.com']);

// Hosts IMAP liberados (os provedores citados na entrevista).
const IMAP_ALLOW = new Set([
  'imap.gmail.com',        // Gmail + Google Workspace
  'imap.secureserver.net', // GoDaddy
  'outlook.office365.com', // Office 365 / Outlook
  'mail.pmlock.mx',        // IMAP próprio (pmlock)
]);

const UA_NAVEGADOR =
  'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 ' +
  '(KHTML, like Gecko) Chrome/120.0 Safari/537.36';

// ── Utilidades ─────────────────────────────────────────────────────────
function mascarar(txt) {
  // Nunca exibir credenciais/links secretos nos logs.
  if (!txt) return '';
  return String(txt).replace(/./g, '•').slice(0, 8) + '…';
}
function log(...a)  { console.log('  ', ...a); }
function cors(res) {
  res.setHeader('Access-Control-Allow-Origin', '*');
  res.setHeader('Access-Control-Allow-Methods', 'GET, POST, OPTIONS');
  res.setHeader('Access-Control-Allow-Headers', 'Content-Type');
}
function json(res, code, obj) {
  cors(res);
  res.writeHead(code, { 'Content-Type': 'application/json; charset=utf-8' });
  res.end(JSON.stringify(obj));
}

// ═══════════════════════════════════════════════════════════════════════
//  PROXY — busca iCal (agenda) e RSS (notícias)
// ═══════════════════════════════════════════════════════════════════════
function buscarUrl(alvo, redirects, cb) {
  let u;
  try { u = new URL(alvo); } catch (e) { return cb(new Error('URL inválida')); }

  if (u.protocol !== 'https:') return cb(new Error('Só HTTPS é permitido'));
  if (!PROXY_ALLOW.has(u.hostname)) return cb(new Error('Domínio bloqueado: ' + u.hostname));

  const opts = {
    method: 'GET',
    headers: {
      'User-Agent': UA_NAVEGADOR,
      'Accept': '*/*',
      'Accept-Language': 'pt-BR,pt;q=0.9',
    },
  };

  const req = https.get(u, opts, (r) => {
    // Segue redirects (o Google às vezes redireciona o .ics / o RSS)
    if ([301, 302, 303, 307, 308].includes(r.statusCode) && r.headers.location) {
      if (redirects <= 0) return cb(new Error('Redirects demais'));
      r.resume();
      let prox = r.headers.location;
      try { prox = new URL(prox, u).href; } catch (e) {}
      return buscarUrl(prox, redirects - 1, cb);
    }
    const chunks = [];
    r.on('data', (d) => chunks.push(d));
    r.on('end', () => cb(null, { status: r.statusCode, body: Buffer.concat(chunks) }));
  });
  req.on('error', (e) => cb(e));
  req.setTimeout(20000, () => { req.destroy(new Error('Tempo esgotado')); });
}

// ═══════════════════════════════════════════════════════════════════════
//  IMAP — cliente mínimo sobre tls (porta 993, somente leitura, BODY.PEEK)
// ═══════════════════════════════════════════════════════════════════════
function imapBuscar({ host, porta, usuario, senhaApp, quantidade }, cb) {
  porta = porta || 993;
  quantidade = Math.min(Math.max(parseInt(quantidade, 10) || 20, 1), 50);

  if (!IMAP_ALLOW.has(host)) {
    return cb(new Error('Host IMAP não autorizado: ' + host));
  }

  let socket;
  let buffer = Buffer.alloc(0);
  let tag = 0;
  const fila = [];          // comandos aguardando resposta
  let finalizado = false;
  let exists = 0;

  function proximoTag() { tag++; return 'A' + String(tag).padStart(4, '0'); }

  function encerrar(err, dados) {
    if (finalizado) return;
    finalizado = true;
    try { if (socket) { socket.write(proximoTag() + ' LOGOUT\r\n'); socket.end(); } } catch (e) {}
    cb(err, dados);
  }

  // Envia comando e resolve quando chega a linha tagueada de conclusão.
  function comando(linha, cbCmd) {
    const t = proximoTag();
    fila.push({ tag: t, cb: cbCmd, buf: Buffer.alloc(0) });
    socket.write(t + ' ' + linha + '\r\n');
  }

  // Detecta o fim de uma resposta respeitando literais {n}.
  function tentarProcessar() {
    if (!fila.length) return;
    const cur = fila[0];
    // Percorre o buffer procurando a linha de conclusão "TAG OK/NO/BAD".
    let pos = 0;
    const buf = buffer;
    while (pos < buf.length) {
      // acha o fim da linha
      let eol = buf.indexOf(0x0a, pos);
      if (eol === -1) return; // linha incompleta, espera mais dados
      const linha = buf.slice(pos, eol + 1);
      const txt = linha.toString('latin1');
      const mLit = txt.match(/\{(\d+)\}\r?\n$/);
      if (mLit) {
        const n = parseInt(mLit[1], 10);
        const inicioLit = eol + 1;
        if (inicioLit + n > buf.length) return; // literal ainda não chegou completo
        pos = inicioLit + n;                    // pula o literal
        continue;
      }
      // linha completa (sem literal pendente)
      const mFim = txt.match(/^([A-Z]\d{4})\s+(OK|NO|BAD)\b(.*)$/);
      if (mFim && mFim[1] === cur.tag) {
        cur.buf = buf.slice(0, eol + 1);
        buffer = buf.slice(eol + 1);
        fila.shift();
        const status = mFim[2];
        const resto = mFim[3];
        cur.cb(status, resto, cur.buf);
        return tentarProcessar(); // pode haver mais na fila
      }
      pos = eol + 1;
    }
  }

  socket = tls.connect({ host, port: porta, servername: host, rejectUnauthorized: true }, () => {
    // aguarda greeting antes de logar
  });
  socket.setTimeout(25000);
  socket.on('timeout', () => encerrar(new Error('Tempo esgotado (IMAP)')));
  socket.on('error', (e) => encerrar(e));

  let greeting = false;
  socket.on('data', (d) => {
    buffer = Buffer.concat([buffer, d]);
    if (!greeting) {
      // primeira linha "* OK ..."
      const i = buffer.indexOf(0x0a);
      if (i === -1) return;
      greeting = true;
      buffer = buffer.slice(i + 1);
      iniciarLogin();
    }
    tentarProcessar();
  });

  function iniciarLogin() {
    const u = '"' + String(usuario).replace(/([\\"])/g, '\\$1') + '"';
    const p = '"' + String(senhaApp).replace(/([\\"])/g, '\\$1') + '"';
    comando('LOGIN ' + u + ' ' + p, (status) => {
      if (status !== 'OK') {
        return encerrar(new Error(
          'Login recusado — verifique a senha de app e a verificação em 2 etapas.'));
      }
      comando('EXAMINE INBOX', (st2, resto, respBuf) => {
        if (st2 !== 'OK') return encerrar(new Error('Não consegui abrir a INBOX.'));
        const mEx = respBuf.toString('latin1').match(/\*\s+(\d+)\s+EXISTS/i);
        exists = mEx ? parseInt(mEx[1], 10) : 0;
        if (exists === 0) return encerrar(null, []);
        const ini = Math.max(1, exists - quantidade + 1);
        const range = ini + ':' + exists;
        const item =
          'FETCH ' + range + ' (FLAGS INTERNALDATE ' +
          'BODY.PEEK[HEADER.FIELDS (DATE FROM SUBJECT MESSAGE-ID CONTENT-TYPE CONTENT-TRANSFER-ENCODING)] ' +
          'BODY.PEEK[TEXT]<0.4000>)';
        comando(item, (st3, r3, fetchBuf) => {
          if (st3 !== 'OK') return encerrar(new Error('Falha ao buscar e-mails.'));
          try {
            const emails = parseFetch(fetchBuf);
            encerrar(null, emails);
          } catch (e) {
            encerrar(new Error('Erro ao processar e-mails: ' + e.message));
          }
        });
      });
    });
  }
}

// ── Parser das respostas FETCH ─────────────────────────────────────────
function parseFetch(buf) {
  const msgs = [];
  let pos = 0;
  const len = buf.length;

  function skipSpaces() { while (pos < len && (buf[pos] === 0x20 || buf[pos] === 0x0d || buf[pos] === 0x0a)) pos++; }

  function parseValue() {
    skipSpaces();
    const c = buf[pos];
    if (c === 0x28) { // (
      pos++;
      const arr = [];
      while (true) {
        skipSpaces();
        if (buf[pos] === 0x29) { pos++; break; }
        if (pos >= len) break;
        arr.push(parseValue());
      }
      return arr;
    }
    if (c === 0x22) { // "  string entre aspas
      pos++;
      let s = '';
      while (pos < len && buf[pos] !== 0x22) {
        if (buf[pos] === 0x5c) pos++;
        s += String.fromCharCode(buf[pos]); pos++;
      }
      pos++;
      return s;
    }
    if (c === 0x7b) { // {  literal
      pos++;
      let num = '';
      while (pos < len && buf[pos] !== 0x7d) { num += String.fromCharCode(buf[pos]); pos++; }
      pos++; // }
      if (buf[pos] === 0x0d) pos++;
      if (buf[pos] === 0x0a) pos++;
      const n = parseInt(num, 10);
      const data = buf.slice(pos, pos + n);
      pos += n;
      return data.toString('utf8');
    }
    // átomo — pode conter [..] com parênteses dentro (ex.: BODY[HEADER.FIELDS (...)])
    let s = '';
    let depth = 0;
    while (pos < len) {
      const ch = buf[pos];
      if (depth === 0 && (ch === 0x20 || ch === 0x28 || ch === 0x29 || ch === 0x0d || ch === 0x0a)) break;
      if (ch === 0x5b) depth++;
      else if (ch === 0x5d) depth--;
      s += String.fromCharCode(ch);
      pos++;
    }
    return s;
  }

  while (pos < len) {
    // procura "* <n> FETCH ("
    skipSpaces();
    if (buf[pos] !== 0x2a) { // não é '*'
      // pula até a próxima quebra de linha
      const nl = buf.indexOf(0x0a, pos);
      if (nl === -1) break;
      pos = nl + 1;
      continue;
    }
    pos++; // *
    skipSpaces();
    // número de sequência
    let seq = '';
    while (pos < len && buf[pos] >= 0x30 && buf[pos] <= 0x39) { seq += String.fromCharCode(buf[pos]); pos++; }
    skipSpaces();
    // palavra (FETCH / EXISTS / etc.)
    let pal = '';
    while (pos < len && buf[pos] !== 0x20 && buf[pos] !== 0x0d && buf[pos] !== 0x0a && buf[pos] !== 0x28) {
      pal += String.fromCharCode(buf[pos]); pos++;
    }
    if (pal.toUpperCase() !== 'FETCH') {
      const nl = buf.indexOf(0x0a, pos);
      if (nl === -1) break;
      pos = nl + 1;
      continue;
    }
    skipSpaces();
    const lista = parseValue(); // array de key/value
    const m = { seq, flags: [], internaldate: '', headers: '', text: '' };
    for (let i = 0; i < lista.length - 1; i += 2) {
      const k = String(lista[i]).toUpperCase();
      const v = lista[i + 1];
      if (k === 'FLAGS') m.flags = Array.isArray(v) ? v : [];
      else if (k === 'INTERNALDATE') m.internaldate = v;
      else if (k.startsWith('BODY[HEADER')) m.headers = v;
      else if (k.startsWith('BODY[TEXT')) m.text = v;
    }
    msgs.push(montarEmail(m));
  }
  return msgs;
}

// ── Decodificação MIME ─────────────────────────────────────────────────
function decodeQuotedPrintable(str) {
  return str
    .replace(/=\r?\n/g, '')
    .replace(/=([0-9A-Fa-f]{2})/g, (_, h) => String.fromCharCode(parseInt(h, 16)));
}
function decodeEncodedWords(str) {
  if (!str) return '';
  return str.replace(/=\?([^?]+)\?([BbQq])\?([^?]*)\?=/g, (_, cs, enc, txt) => {
    try {
      let bytes;
      if (enc.toUpperCase() === 'B') {
        bytes = Buffer.from(txt, 'base64');
      } else {
        const t = txt.replace(/_/g, ' ');
        bytes = Buffer.from(decodeQuotedPrintable(t), 'latin1');
      }
      const charset = (cs || 'utf-8').toLowerCase();
      if (charset.includes('utf-8')) return bytes.toString('utf8');
      if (charset.includes('iso-8859') || charset.includes('latin')) return bytes.toString('latin1');
      return bytes.toString('utf8');
    } catch (e) { return txt; }
  }).replace(/\?=\s*=\?/g, ''); // junta palavras codificadas adjacentes
}
function pegarHeader(headers, nome) {
  const re = new RegExp('^' + nome + ':\\s*(.*(?:\\r?\\n[ \\t].*)*)', 'im');
  const m = headers.match(re);
  return m ? m[1].replace(/\r?\n[ \t]+/g, ' ').trim() : '';
}
function stripHtml(html) {
  return html
    .replace(/<style[\s\S]*?<\/style>/gi, ' ')
    .replace(/<script[\s\S]*?<\/script>/gi, ' ')
    .replace(/<[^>]+>/g, ' ')
    .replace(/&nbsp;/g, ' ').replace(/&amp;/g, '&').replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>').replace(/&#39;/g, "'").replace(/&quot;/g, '"')
    .replace(/\s+/g, ' ').trim();
}
function extrairTrecho(rawText, headers) {
  if (!rawText) return '';
  let corpo = rawText;
  const cte = pegarHeader(headers, 'Content-Transfer-Encoding').toLowerCase();
  const ct = pegarHeader(headers, 'Content-Type').toLowerCase();

  // Multipart? tenta achar a parte text/plain
  const mBound = ct.match(/boundary="?([^";]+)"?/i);
  if (mBound) {
    const partes = rawText.split('--' + mBound[1]);
    let escolhida = '';
    for (const p of partes) {
      if (/content-type:\s*text\/plain/i.test(p)) { escolhida = p; break; }
      if (!escolhida && /content-type:\s*text\/html/i.test(p)) escolhida = p;
    }
    if (escolhida) {
      const sep = escolhida.indexOf('\r\n\r\n') >= 0 ? escolhida.indexOf('\r\n\r\n') + 4
                                                     : escolhida.indexOf('\n\n') + 2;
      const cabecalhoParte = escolhida.slice(0, sep);
      let dados = escolhida.slice(sep);
      const cteP = (cabecalhoParte.match(/content-transfer-encoding:\s*(\S+)/i) || [])[1] || '';
      if (/base64/i.test(cteP)) dados = Buffer.from(dados.replace(/\s+/g, ''), 'base64').toString('utf8');
      else if (/quoted-printable/i.test(cteP)) dados = decodeQuotedPrintable(dados);
      corpo = /text\/html/i.test(cabecalhoParte) ? stripHtml(dados) : dados;
    }
  } else {
    if (/base64/i.test(cte)) { try { corpo = Buffer.from(rawText.replace(/\s+/g, ''), 'base64').toString('utf8'); } catch (e) {} }
    else if (/quoted-printable/i.test(cte)) corpo = decodeQuotedPrintable(rawText);
    if (/text\/html/i.test(ct)) corpo = stripHtml(corpo);
  }
  corpo = corpo.replace(/\r?\n/g, ' ').replace(/\s+/g, ' ').trim();
  return corpo.slice(0, 500);
}
function montarEmail(m) {
  const h = m.headers || '';
  const de = decodeEncodedWords(pegarHeader(h, 'From'));
  const assunto = decodeEncodedWords(pegarHeader(h, 'Subject')) || '(sem assunto)';
  const data = pegarHeader(h, 'Date');
  const id = pegarHeader(h, 'Message-ID') || ('seq-' + m.seq);
  const lido = (m.flags || []).some((f) => String(f).toLowerCase() === '\\seen');
  return {
    id,
    remetente: de,
    assunto,
    data,
    trecho: extrairTrecho(m.text || '', h),
    lido,
  };
}

// ═══════════════════════════════════════════════════════════════════════
//  SERVIDOR HTTP
// ═══════════════════════════════════════════════════════════════════════
const servidor = http.createServer((req, res) => {
  const u = new URL(req.url, 'http://' + HOST_LOCAL);

  // Preflight CORS
  if (req.method === 'OPTIONS') {
    cors(res);
    res.writeHead(204);
    return res.end();
  }

  // Ping
  if (req.method === 'GET' && u.pathname === '/ping') {
    return json(res, 200, { ok: true, antena: 'Jarvis', porta: PORTA });
  }

  // Proxy (agenda iCal + notícias RSS)
  if (req.method === 'GET' && u.pathname === '/proxy') {
    const alvo = u.searchParams.get('url');
    if (!alvo) return json(res, 400, { ok: false, erro: 'Falta o parâmetro url' });
    let host = '';
    try { host = new URL(alvo).hostname; } catch (e) {}
    log('proxy →', host || '(url inválida)');
    if (!host || !PROXY_ALLOW.has(host)) {
      return json(res, 403, { ok: false, erro: 'Domínio não autorizado' });
    }
    return buscarUrl(alvo, 3, (err, out) => {
      if (err) return json(res, 502, { ok: false, erro: err.message });
      cors(res);
      const ct = alvo.includes('/rss') || alvo.includes('news.google')
        ? 'application/xml; charset=utf-8'
        : 'text/calendar; charset=utf-8';
      res.writeHead(out.status || 200, { 'Content-Type': ct });
      res.end(out.body);
    });
  }

  // E-mails (IMAP)
  if (req.method === 'POST' && u.pathname === '/emails') {
    let body = '';
    req.on('data', (d) => { body += d; if (body.length > 1e6) req.destroy(); });
    req.on('end', () => {
      let p;
      try { p = JSON.parse(body); } catch (e) { return json(res, 400, { ok: false, erro: 'JSON inválido' }); }
      const { host, usuario, senhaApp, quantidade, porta } = p;
      if (!host || !usuario || !senhaApp) {
        return json(res, 400, { ok: false, erro: 'Faltam host, usuario ou senhaApp' });
      }
      if (!IMAP_ALLOW.has(host)) {
        log('IMAP bloqueado →', host);
        return json(res, 403, { ok: false, erro: 'Host IMAP não autorizado: ' + host });
      }
      log('emails →', usuario, '@', host, 'senha:', mascarar(senhaApp));
      imapBuscar({ host, porta, usuario, senhaApp, quantidade }, (err, emails) => {
        if (err) return json(res, 200, { ok: false, erro: err.message });
        json(res, 200, { ok: true, emails });
      });
    });
    return;
  }

  json(res, 404, { ok: false, erro: 'Rota não encontrada' });
});

servidor.on('error', (e) => {
  if (e.code === 'EADDRINUSE') {
    console.error('\n  ❌ A porta ' + PORTA + ' já está em uso.');
    console.error('     Feche o outro programa que a usa, ou já tem uma antena rodando.');
    console.error('     No Mac/Linux: lsof -i :' + PORTA + '   |   No Windows: netstat -ano | findstr ' + PORTA + '\n');
  } else {
    console.error('  ❌ Erro na antena:', e.message);
  }
  process.exit(1);
});

servidor.listen(PORTA, HOST_LOCAL, () => {
  console.log('\n  ╔══════════════════════════════════════════════════════════╗');
  console.log('  ║   ⚡  ANTENA DO JARVIS ONLINE — porta ' + PORTA + '                 ║');
  console.log('  ║   Pode abrir o jarvis.html (dois cliques).                ║');
  console.log('  ║   Deixe este terminal aberto — é a antena.                ║');
  console.log('  ╚══════════════════════════════════════════════════════════╝\n');
});
