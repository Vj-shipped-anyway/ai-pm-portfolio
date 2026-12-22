// Run by the policy owner. Checks the rulebook, seals each rule in a numbered slot, signs one view per role.
import { canon, commit } from './checker.js';
const SLOTS = 8;
const te = new TextEncoder();
const hex = (b) => Buffer.from(b).toString('hex');
export const newKey = () => crypto.subtle.generateKey({ name: 'ECDSA', namedCurve: 'P-256' }, true, ['sign', 'verify']);
export const publicJwk = async (k) => { const { kty, crv, x, y } = await crypto.subtle.exportKey('jwk', k.publicKey); return { kty, crv, x, y }; };
export async function sign(key, body) {
  return { body, sig: hex(await crypto.subtle.sign({ name: 'ECDSA', hash: 'SHA-256' }, key.privateKey, te.encode(canon(body)))) };
}

export function lint(topic) {
  const rules = topic.rules, ids = new Map(rules.map((r) => [r.id, r]));
  const problems = [];
  if (rules.length > SLOTS) problems.push(`more than ${SLOTS} rules`);
  if (ids.size !== rules.length) problems.push('duplicate rule id');
  for (const r of rules) for (const b of r.beats) {
    if (!ids.has(b)) problems.push(`${r.id} overrules unknown rule ${b}`);
    // Naming a rule the reader cannot see would reveal that it exists.
    else for (const role of r.readers) if (!ids.get(b).readers.includes(role)) problems.push(`${r.id} would reveal ${b} to ${role}`);
  }
  const seen = new Map();
  const loop = (id) => { if (seen.get(id) === 1) return true; if (seen.get(id) === 2) return false; seen.set(id, 1); const l = (ids.get(id)?.beats ?? []).some(loop); seen.set(id, 2); return l; };
  if (rules.some((r) => loop(r.id))) problems.push('rules overrule each other in a circle');
  for (const [role, notice] of Object.entries(topic.notice)) {
    if (!notice && rules.some((r) => !r.readers.includes(role))) problems.push(`${role} is told nothing is hidden, but something is`);
  }
  return problems;
}

export async function publish(topic, ownerKey, { skipLint = false } = {}) {
  const problems = lint(topic);
  if (problems.length && !skipLint) throw new Error(problems.join('; '));
  const salt = () => hex(crypto.getRandomValues(new Uint8Array(16)));
  const cells = [];
  for (let slot = 0; slot < SLOTS; slot++) {
    const src = topic.rules[slot];
    // Empty slots hold random padding, so an unopened slot does not say whether a rule is behind it.
    const rule = src ? { id: src.id, text: src.text, when: src.when, then: src.then, beats: src.beats } : null;
    const s = salt();
    cells.push({ slot, salt: s, rule, hash: await commit(s, rule), readers: src?.readers ?? [] });
  }
  const views = {};
  for (const [role, notice] of Object.entries(topic.notice)) {
    const mine = cells.filter((c) => c.rule && c.readers.includes(role));
    views[role] = {
      view: await sign(ownerKey, { type: 'view', topic: topic.topic, version: topic.version, role, notice, slots: cells.map((c) => c.hash), open: mine.map((c) => c.slot) }),
      opened: mine.map(({ slot, salt, rule }) => ({ slot, salt, rule })),
    };
  }
  return views;
}
