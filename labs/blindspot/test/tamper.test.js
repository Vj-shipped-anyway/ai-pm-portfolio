import test from 'node:test';
import assert from 'node:assert/strict';
import { check, decide } from '../checker.js';
import { topics } from '../rulebook.js';
import { rnd, pick, clone, trust, values, factsFor, readable, make } from './setup.js';

test('random tampering never yields an accepted certificate with a wrong answer', async () => {
  const paths = (x, p = []) => (x && typeof x === 'object' ? [p, ...Object.keys(x).flatMap((k) => paths(x[k], [...p, k]))] : [p]);
  const junk = [true, false, 0, 1, 300, 5000, -1, '', 'allowed', 'final', 'rm', 'credit', null, [], {}];
  let accepted = 0, rejected = 0;
  for (let i = 0; i < 20000; i++) {
    const t = pick(topics), role = pick([t.asker, t.reviewer]);
    const rules = readable(t, role);
    const facts = Object.fromEntries(factsFor(rules).map((f) => [f, pick(values[f])]));
    const c = clone(make(t.topic, role, facts));
    for (let k = 1 + rnd(3); k--;) {
      const p = pick(paths(c).filter((q) => q.length));
      const parent = p.slice(0, -1).reduce((o, key) => o?.[key], c);
      if (!parent || typeof parent !== 'object') continue;
      const key = p.at(-1);
      if (rnd(4) === 0) Array.isArray(parent) ? parent.splice(key, 1) : delete parent[key];
      else parent[key] = clone(pick(junk));
    }
    let got;
    try { got = await check(c, trust); } catch { rejected++; continue; }
    accepted++;
    const tt = topics.find((x) => x.topic === got.topic);
    const want = decide(readable(tt, got.role), got.facts);
    assert.equal(got.answer, want.answer);
    assert.equal(got.standing, tt.notice[got.role] ? 'provisional' : 'final');
  }
  console.log(`# ${rejected} tampered certificates rejected; ${accepted} accepted, all still true (harmless or no-op edits)`);
});
