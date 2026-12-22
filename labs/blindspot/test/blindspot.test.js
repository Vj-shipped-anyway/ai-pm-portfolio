import test from 'node:test';
import assert from 'node:assert/strict';
import { check, decide, canon, digest } from '../checker.js';
import { answer } from '../assistant.js';
import { audit } from '../record.js';
import { publish, lint, sign } from '../publisher.js';
import { topics } from '../rulebook.js';
import { rnd, pick, clone, owner, issuer, stranger, cred, keys, trust, views, combos, factsFor, readable, make, rejects } from './setup.js';

test('every question in the demo rulebook: honest certificates are accepted, for both roles', async () => {
  let n = 0;
  for (const t of topics) for (const role of [t.asker, t.reviewer]) {
    const rules = readable(t, role);
    for (const facts of combos(factsFor(rules))) { await check(make(t.topic, role, facts), trust); n++; }
  }
  console.log(`# accepted ${n} honest certificates`);
});

test('a final answer always equals the answer under every rule; a hidden rule only ever bites a provisional one', async () => {
  let bites = 0, n = 0;
  for (const t of topics) for (const facts of combos(factsFor(t.rules))) {
    const seen = await check(make(t.topic, t.asker, facts), trust);
    const full = decide(t.rules, facts).answer;
    n++;
    if (seen.answer !== full) { bites++; assert.equal(seen.standing, 'provisional'); }
  }
  assert.ok(bites > 0);
  console.log(`# ${bites} of ${n} questions have a different answer once the hidden rule is applied; all were marked provisional`);
});

test('random rulebooks: the same property, and the two decision procedures agree', async () => {
  const names = ['a', 'b', 'c'];
  let books = 0, bites = 0, n = 0;
  while (books < 3000) {
    const rules = [...Array(1 + rnd(8))].map((_, i) => ({
      id: `R${i}`, text: 'x', then: pick(['allow', 'deny', 'cancel']), readers: rnd(4) ? ['rm', 'compliance'] : ['compliance'],
      when: names.filter(() => rnd(2)).map((f) => [f, 'is', !!rnd(2)]),
      beats: [...Array(i)].map((_, j) => `R${j}`).filter(() => !rnd(3)),
    }));
    const hidden = rules.some((r) => r.readers.length === 1);
    const t = { topic: 't', version: 1, notice: { rm: hidden, compliance: false }, rules };
    if (lint(t).length) continue;
    books++;
    const visible = rules.filter((r) => r.readers.includes('rm'));
    for (let m = 0; m < 8; m++) {
      const facts = { a: !!(m & 1), b: !!(m & 2), c: !!(m & 4) };
      const mine = answer({ credential: 0, view: { body: { topic: 't', notice: hidden } }, opened: visible.map((rule) => ({ rule })) }, facts).result;
      assert.equal(canon({ ...decide(visible, facts), standing: mine.standing }), canon(mine));
      n++;
      if (decide(rules, facts).answer !== mine.answer) { bites++; assert.equal(mine.standing, 'provisional'); }
    }
  }
  console.log(`# ${n} questions over ${books} random rulebooks, ${bites} changed by a hidden rule, 0 of them marked final`);
});

test('when an answer is given with facts left out, no value of those facts could change it', async () => {
  let given = 0, asked = 0;
  for (const t of topics) for (const role of [t.asker, t.reviewer]) {
    const rules = readable(t, role), names = factsFor(rules);
    for (const facts of combos(names)) {
      if (rnd(3)) continue; // a third of the combinations keeps this quick
      const part = Object.fromEntries(Object.entries(facts).filter(() => rnd(2)));
      const got = await check(make(t.topic, role, part), trust);
      if (got.answer === 'needs_facts') { asked++; continue; }
      given++;
      for (const rest of combos(names.filter((n) => !(n in part)))) assert.equal(decide(rules, { ...part, ...rest }).answer, got.answer);
    }
  }
  assert.ok(given > 10 && asked > 10);
  console.log(`# ${given} answers given early, ${asked} asked for more facts`);
});

test('named forgeries are rejected', async () => {
  const facts = { ltv: 60, cover: 1.4, missed: true, cured: false, floodZone: false, insured: false };
  const base = () => clone(make('loan_extension', 'rm', facts));
  const edit = (f) => { const c = base(); f(c); return c; };
  const find = (c, id) => c.opened.find((o) => o.rule.id === id);
  await rejects(edit((c) => { c.result.answer = 'allowed'; }), /claimed result/);
  await rejects(edit((c) => { c.result.standing = 'final'; }), /claimed result/);
  await rejects(edit((c) => { c.view.body.notice = false; c.result.standing = 'final'; }), /signature/);
  await rejects(edit((c) => { c.opened = c.opened.filter((o) => o.rule.id !== 'L4'); }), /left out/);
  await rejects(edit((c) => { find(c, 'L4').rule.when[0][2] = false; }), /altered/);
  await rejects(edit((c) => { c.opened[0].rule.text = 'Anything goes.'; }), /altered/);
  await rejects(edit((c) => { c.credential.body.role = 'credit'; }), /signature/);
  await rejects(edit((c) => { c.view = clone(views.loan_extension.credit.view); }), /different role/);
  await rejects(edit((c) => { c.question.topic = 'payment_release'; }), /different topic/);
  await rejects(edit((c) => { c.note = 'approved by credit risk'; }), /extra fields/);
  await rejects(edit((c) => { c.question.facts.ltv = '60'; }), /malformed/);
  await rejects(edit((c) => { c.question.facts.ltv = true; }), /wrong type/);
  await rejects(edit((c) => { [c.credential, c.view] = [c.view, c.credential]; }), /malformed|missing|signature/);
  // Leak the restricted rule to someone who may not see it.
  await rejects(edit((c) => { c.opened.push(clone(views.loan_extension.credit.opened.find((o) => o.rule.id === 'L7'))); }), /extra one/);
  // Signed by the wrong key; expired; genuine but superseded.
  await rejects({ ...base(), view: await sign(stranger, base().view.body) }, /signature/);
  await rejects({ ...base(), credential: await sign(issuer, { ...cred.rm.body, expires: '2026-12-21' }) }, /expired/);
  await rejects(base(), /not the current one/, { ...trust, versions: { ...trust.versions, loan_extension: 4 } });
});

const facts = { ltv: 60, cover: 1.4, missed: false, cured: false, floodZone: false, insured: false };
async function file({ atCap = false, outcome = 'approved', key = keys.credit, asked = make('loan_extension', 'rm', facts), reviewed = make('loan_extension', 'credit', { ...facts, atCap }) } = {}) {
  return { asked, reviewed, decision: await sign(key, { type: 'decision', asked: await digest(asked), reviewed: await digest(reviewed), outcome }) };
}
test('a whole case: asked, reviewed, decided, audited', async () => {
  assert.deepEqual(await audit(await file(), trust), { outcome: 'approved', askedBy: 'demo-rm', decidedBy: 'demo-credit', hidden: ['L7'], changedByHiddenRule: false });
  assert.equal((await audit(await file({ atCap: true, outcome: 'declined' }), trust)).changedByHiddenRule, true);
});
test('a bad case file is rejected', async () => {
  const bad = async (rec, why) => assert.rejects(audit(await rec, trust), why);
  await bad(file({ atCap: true }), /full rules do not allow/);
  await bad(file({ key: keys.rm }), /signature/);
  await bad(file({ reviewed: make('loan_extension', 'rm', facts) }), /reviewing role/);
  await bad(file({ reviewed: make('loan_extension', 'credit', { ...facts, ltv: 50, atCap: false }) }), /different value for ltv/);
  await bad(file({ reviewed: make('payment_release', 'payments', { changed: false, calledBack: false, amount: 1 }) }), /different topics/);
  const swapped = await file({ atCap: true, outcome: 'declined' });
  swapped.reviewed = make('loan_extension', 'credit', { ...facts, atCap: false });
  await bad(swapped, /different case/);
  // One person holding both roles.
  const credential = await sign(issuer, { ...cred.credit.body, person: 'demo-rm' });
  await bad(file({ reviewed: { ...make('loan_extension', 'credit', { ...facts, atCap: false }), credential } }), /own request/);
  // A dishonest owner tells the asker nothing is hidden. The asker cannot tell; the auditor can.
  const lied = await publish({ ...topics[0], notice: { rm: false, credit: false } }, owner, { skipLint: true });
  const asked = { ...make('loan_extension', 'rm', facts), ...lied.rm }; asked.result = { ...asked.result, standing: 'final' };
  const reviewed = { ...make('loan_extension', 'credit', { ...facts, atCap: false }), ...lied.credit };
  assert.equal((await check(asked, trust)).standing, 'final');
  await bad(file({ asked, reviewed }), /told nothing was hidden/);
});

test('a relationship manager gets the same certificate shape whether or not a hidden rule exists', async () => {
  const t = topics[0];
  const without = { ...t, rules: t.rules.filter((r) => r.id !== 'L7') }; // notice stays on as cover
  const blank = (v) => canon(v).replace(/[0-9a-f]{32,}/g, (h) => `<${h.length}>`);
  const a = (await publish(t, owner)).rm, b = (await publish(without, owner)).rm;
  assert.equal(blank(a), blank(b));
});

test('the publisher refuses rulebooks that would leak or mislead', () => {
  const t = clone(topics[0]);
  assert.match(lint({ ...t, notice: { rm: false, credit: false } }).join(), /nothing is hidden, but something is/);
  t.rules[4].beats.push('L7');
  assert.match(lint(t).join(), /reveal L7 to rm/);
});
