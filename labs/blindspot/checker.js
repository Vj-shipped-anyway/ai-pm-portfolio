// The checker. No AI, no network, no dependencies. This is the only file you have to trust.
//
// check(cert, trust) recomputes the answer from signed rules and rejects the certificate
// unless every step holds. It never believes the certificate's own claims.
//
//   cert  = { credential, view, opened, question, result }   (untrusted)
//   trust = { ownerKey, issuerKey, versions, today }          (yours, obtained separately)

const SLOTS = 8;
const te = new TextEncoder();
const fail = (why) => { throw new Error(why); };
const need = (ok, why) => { if (!ok) fail(why); };
const isObj = (x) => x !== null && typeof x === 'object' && !Array.isArray(x);
const isStr = (x) => typeof x === 'string' && x.length > 0;
const isVal = (x) => typeof x === 'boolean' || (typeof x === 'number' && Number.isFinite(x));

// Exact keys only, so nothing unchecked can ride along inside an accepted certificate.
function shape(x, keys, name) {
  need(isObj(x), `${name} is malformed`);
  need(Object.keys(x).sort().join() === [...keys].sort().join(), `${name} has missing or extra fields`);
}

// One byte string per value: sorted keys, no whitespace.
export function canon(x) {
  if (Array.isArray(x)) return `[${x.map(canon).join()}]`;
  if (isObj(x)) return `{${Object.keys(x).sort().map((k) => JSON.stringify(k) + ':' + canon(x[k])).join()}}`;
  return JSON.stringify(x);
}
const hex = (buf) => [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, '0')).join('');
const unhex = (s) => new Uint8Array((s.match(/../g) ?? []).map((h) => parseInt(h, 16)));
export const digest = async (x) => hex(await crypto.subtle.digest('SHA-256', te.encode(canon(x))));
export const commit = (salt, rule) => digest([salt, rule]);

export async function signed(doc, key, type, keys) {
  shape(doc, ['body', 'sig'], type);
  shape(doc.body, ['type', ...keys], type);
  need(doc.body.type === type, `${type} has the wrong type`);
  need(typeof doc.sig === 'string' && /^[0-9a-f]{128}$/.test(doc.sig), `${type} signature is malformed`);
  const k = await crypto.subtle.importKey('jwk', key, { name: 'ECDSA', namedCurve: 'P-256' }, false, ['verify']);
  const ok = await crypto.subtle.verify({ name: 'ECDSA', hash: 'SHA-256' }, k, unhex(doc.sig), te.encode(canon(doc.body)));
  need(ok, `${type} signature does not verify`);
  return doc.body;
}

const OPS = { is: (a, b) => a === b, atMost: (a, b) => a <= b, over: (a, b) => a > b, atLeast: (a, b) => a >= b, under: (a, b) => a < b };

function checkRule(r) {
  shape(r, ['id', 'text', 'when', 'then', 'beats'], 'rule');
  need(isStr(r.id) && isStr(r.text) && ['allow', 'deny', 'cancel'].includes(r.then), 'rule is malformed');
  need(Array.isArray(r.when) && Array.isArray(r.beats) && r.beats.every(isStr), 'rule is malformed');
  for (const c of r.when) {
    need(Array.isArray(c) && c.length === 3 && isStr(c[0]) && Object.hasOwn(OPS, c[1]) && isVal(c[2]), 'rule condition is malformed');
  }
}

// Apply the rules. A rule counts when its conditions hold and no counting rule beats it.
// A 'cancel' rule only switches others off; it gives no verdict of its own.
export function decide(rules, facts) {
  const used = new Set(rules.flatMap((r) => r.when.map((c) => c[0])));
  const known = (f) => Object.hasOwn(facts, f);
  const ignored = Object.keys(facts).filter((f) => !used.has(f)).sort();
  const met = ([f, op, v]) => {
    need(typeof facts[f] === typeof v, `fact ${f} has the wrong type`);
    return OPS[op](facts[f], v);
  };
  // One failed condition rules a rule out, whatever its other facts are. Ask only about the rest.
  const possible = rules.filter((r) => r.when.filter((c) => known(c[0])).every(met));
  const missing = [...new Set(possible.flatMap((r) => r.when.map((c) => c[0])).filter((f) => !known(f)))].sort();
  if (missing.length) return { answer: 'needs_facts', because: [], overruled: [], missing, ignored };
  const live = possible;
  const status = new Map(); // id -> true if the rule counts, false if it is overruled
  while (status.size < live.length) {
    const before = status.size;
    for (const r of live) {
      const rivals = live.filter((o) => o.beats.includes(r.id));
      if (rivals.some((o) => status.get(o.id))) status.set(r.id, false);
      else if (rivals.every((o) => status.has(o.id))) status.set(r.id, true);
    }
    need(status.size > before, 'rules overrule each other in a circle');
  }
  const counts = live.filter((r) => status.get(r.id));
  const winner = (r) => counts.filter((o) => o.beats.includes(r.id)).map((o) => o.id).sort()[0];
  const verdicts = new Set(counts.map((r) => r.then).filter((v) => v !== 'cancel'));
  const answer = verdicts.size === 0 ? 'not_covered' : verdicts.size === 2 ? 'conflict' : verdicts.has('allow') ? 'allowed' : 'not_allowed';
  return {
    answer, missing, ignored,
    because: counts.map((r) => r.id).sort(),
    overruled: live.filter((r) => !status.get(r.id)).map((r) => [r.id, winner(r)]).sort(),
  };
}

export async function check(cert, trust) {
  shape(cert, ['credential', 'view', 'opened', 'question', 'result'], 'certificate');

  // 1. Who is asking, according to the identity issuer.
  const who = await signed(cert.credential, trust.issuerKey, 'credential', ['person', 'role', 'key', 'expires']);
  need(who.expires >= trust.today, 'credential has expired');

  // 2. What that role may see, according to the policy owner, in the current version.
  const view = await signed(cert.view, trust.ownerKey, 'view', ['topic', 'version', 'role', 'slots', 'open', 'notice']);
  need(view.role === who.role, 'view belongs to a different role');
  need(view.version === trust.versions[view.topic], 'policy version is not the current one');
  need(view.slots.length === SLOTS, 'view has the wrong number of slots');

  // 3. The question is about that topic.
  const q = cert.question;
  shape(q, ['topic', 'facts'], 'question');
  need(q.topic === view.topic, 'question is about a different topic');
  need(isObj(q.facts) && Object.values(q.facts).every(isVal), 'facts are malformed');

  // 4. Every rule this role may see is shown, unaltered. Nothing else is shown.
  need(Array.isArray(cert.opened), 'opened rules are malformed');
  cert.opened.forEach((o) => shape(o, ['slot', 'salt', 'rule'], 'opened rule'));
  need(canon(cert.opened.map((o) => o.slot)) === canon(view.open), 'a rule this role may see was left out, or an extra one was added');
  for (const o of cert.opened) {
    checkRule(o.rule);
    need(await commit(o.salt, o.rule) === view.slots[o.slot], `rule ${o.rule.id} was altered`);
  }

  // 5. Recompute the answer and compare it with the claim.
  const standing = view.notice ? 'provisional' : 'final';
  const truth = { ...decide(cert.opened.map((o) => o.rule), q.facts), standing };
  need(canon(cert.result) === canon(truth), `the claimed result is not what the rules give (${truth.answer}, ${truth.standing})`);
  return { person: who.person, role: who.role, key: who.key, topic: view.topic, version: view.version, facts: q.facts, ...truth };
}
