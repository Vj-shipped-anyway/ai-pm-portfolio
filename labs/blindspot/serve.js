// node serve.js   Serves the page on this machine only and connects its question box to the local model.
import http from 'node:http';
import { readFileSync } from 'node:fs';
import { topics } from './rulebook.js';
import { propose, screen } from './intake.js';
const port = Number(process.env.PORT ?? 8090);
const send = (res, code, type, body) => { res.writeHead(code, { 'content-type': type }); res.end(body); };
http.createServer(async (req, res) => {
  if (req.method === 'GET' && req.url === '/') return send(res, 200, 'text/html; charset=utf-8', readFileSync(new URL('dist/index.html', import.meta.url)));
  // The content type rule stops other websites open in the same browser from posting here.
  if (req.method !== 'POST' || req.url !== '/intake' || req.headers['content-type'] !== 'application/json') return send(res, 404, 'text/plain', 'not found');
  try {
    let body = '';
    for await (const chunk of req) { body += chunk; if (body.length > 5000) throw new Error('question is too long'); }
    const { topic, text } = JSON.parse(body), t = topics.find((x) => x.topic === topic);
    if (!t || typeof text !== 'string' || !text.trim()) throw new Error('ask a question about a known topic');
    const names = [...new Set(t.rules.filter((r) => r.readers.includes(t.asker)).flatMap((r) => r.when.map((c) => c[0])))];
    send(res, 200, 'application/json', JSON.stringify(screen(text, names, await propose(text, names))));
  } catch (e) { send(res, 400, 'application/json', JSON.stringify({ error: e.message })); }
}).listen(port, '127.0.0.1', () => console.log(`http://127.0.0.1:${port}`));
