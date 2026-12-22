import assert from 'node:assert/strict';
import { check } from '../checker.js';
import { answer } from '../assistant.js';
import { publish, sign, newKey, publicJwk } from '../publisher.js';
import { topics } from '../rulebook.js';

let seed = 20261222;
export const rnd = (n) => { seed = (Math.imul(seed, 1103515245) + 12345) >>> 0; return Math.floor((seed / 2 ** 32) * n); };
export const pick = (a) => a[rnd(a.length)];
export const clone = (x) => JSON.parse(JSON.stringify(x));

export const owner = await newKey(), issuer = await newKey(), stranger = await newKey();
export const roles = topics.flatMap((t) => [t.asker, t.reviewer]);
export const cred = {}, keys = {}, views = {};
for (const role of roles) {
  keys[role] = await newKey();
  cred[role] = await sign(issuer, { type: 'credential', person: `demo-${role}`, role, key: await publicJwk(keys[role]), expires: '2027-12-31' });
}
for (const t of topics) views[t.topic] = await publish(t, owner);
export const trust = {
  ownerKey: await publicJwk(owner), issuerKey: await publicJwk(issuer), today: '2026-12-22',
  versions: Object.fromEntries(topics.map((t) => [t.topic, t.version])),
  reviewers: Object.fromEntries(topics.map((t) => [t.topic, t.reviewer])),
};

const yn = [true, false];
export const values = { ltv: [0, 65, 66, 75, 76], cover: [1, 1.25, 2], missed: yn, cured: yn, floodZone: yn, insured: yn, atCap: yn, approved: yn, tooRisky: yn, share: [1, 5, 6], restricted: yn, changed: yn, calledBack: yn, amount: [0, 50000, 50001] };
export const combos = (names) => names.reduce((acc, n) => acc.flatMap((c) => values[n].map((v) => ({ ...c, [n]: v }))), [{}]);
export const factsFor = (rules) => [...new Set(rules.flatMap((r) => r.when.map((c) => c[0])))];
export const readable = (t, role) => t.rules.filter((r) => r.readers.includes(role));
export const make = (topic, role, facts) => answer({ credential: cred[role], ...views[topic][role] }, facts);
export const rejects = (cert, why, tr = trust) => assert.rejects(check(cert, tr), why);
