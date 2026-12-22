// Publishes the demo rulebook with fresh keys and writes one self-contained page to dist/index.html.
// The owner's and issuer's private keys are never written anywhere; they end with this process.
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { publish, sign, newKey, publicJwk } from './publisher.js';
import { topics, facts } from './rulebook.js';
const read = (f) => readFileSync(new URL(f, import.meta.url), 'utf8');
const owner = await newKey(), issuer = await newKey();
const cred = {}, views = {}, demoKeys = {};
const PEOPLE = { rm: 'R. Demo', credit: 'C. Demo', adviser: 'A. Demo', control: 'O. Demo', branch: 'B. Demo', payments: 'P. Demo' };
for (const [role, person] of Object.entries(PEOPLE)) {
  const key = await newKey();
  cred[role] = await sign(issuer, { type: 'credential', person, role, key: await publicJwk(key), expires: '2027-12-31' });
  // Only so that a visitor can play the reviewer. A real reviewer's key stays on their own device.
  demoKeys[role] = await crypto.subtle.exportKey('jwk', key.privateKey);
}
for (const t of topics) views[t.topic] = await publish(t, owner);
const by = (f) => Object.fromEntries(topics.map((t) => [t.topic, f(t)]));
const source = read('checker.js');
const data = { cred, views, demoKeys, facts, source, topics: by(({ business, title, asker, reviewer }) => ({ business, title, asker, reviewer })),
  trust: { ownerKey: await publicJwk(owner), issuerKey: await publicJwk(issuer), versions: by((t) => t.version), reviewers: by((t) => t.reviewer), today: '2026-12-22' } };
const plain = (s) => s.replace(/^import .*\n/gm, '').replace(/^export /gm, '');
const parts = { DATA: JSON.stringify(data).replaceAll('<', '\\u003c'), CHECKER: plain(source), RECORD: plain(read('record.js')), ASSISTANT: plain(read('assistant.js')) };
mkdirSync(new URL('dist/', import.meta.url), { recursive: true });
writeFileSync(new URL('dist/index.html', import.meta.url), read('page.html').replace(/\/\*(DATA|CHECKER|RECORD|ASSISTANT)\*\//g, (_, k) => parts[k]));
