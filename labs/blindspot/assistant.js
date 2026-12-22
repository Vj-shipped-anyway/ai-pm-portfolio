// Produces answers with certificates. Untrusted: a bug or a lie here must be caught by checker.js.
// It decides by recursion on purpose, so it does not share the checker's decision code.
export function answer({ credential, view, opened }, facts) {
  const rules = opened.map((o) => o.rule);
  const used = [...new Set(rules.flatMap((r) => r.when.map((c) => c[0])))].sort();
  const ignored = Object.keys(facts).filter((f) => !used.includes(f)).sort();
  const standing = view.body.notice ? 'provisional' : 'final';
  const test = { is: (a, b) => a === b, atMost: (a, b) => a <= b, over: (a, b) => a > b, atLeast: (a, b) => a >= b, under: (a, b) => a < b };
  const ruledOut = (r) => r.when.some(([f, op, v]) => f in facts && !test[op](facts[f], v));
  const missing = used.filter((f) => !(f in facts) && rules.some((r) => !ruledOut(r) && r.when.some((c) => c[0] === f)));
  const base = { answer: 'needs_facts', because: [], overruled: [], missing, ignored, standing };
  if (!missing.length) {
    const live = rules.filter((r) => !ruledOut(r));
    const beatenBy = (r) => live.filter((o) => o.beats.includes(r.id) && !beatenBy(o)).map((o) => o.id).sort()[0];
    const standingRules = live.filter((r) => !beatenBy(r));
    const says = (v) => standingRules.some((r) => r.then === v);
    base.answer = says('allow') ? (says('deny') ? 'conflict' : 'allowed') : says('deny') ? 'not_allowed' : 'not_covered';
    base.because = standingRules.map((r) => r.id).sort();
    base.overruled = live.filter(beatenBy).map((r) => [r.id, beatenBy(r)]).sort();
  }
  return { credential, view, opened, question: { topic: view.body.topic, facts }, result: base };
}
