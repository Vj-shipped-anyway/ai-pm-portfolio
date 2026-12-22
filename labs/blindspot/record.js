// Audits a finished case: the asker's answer, the reviewer's answer and the reviewer's signed decision.
// Run by someone who may see everything. No AI. Needs only checker.js.
import { check, signed, digest, canon } from './checker.js';

export async function audit(record, trust) {
  const need = (ok, why) => { if (!ok) throw new Error(why); };
  need(record && canon(Object.keys(record).sort()) === '["asked","decision","reviewed"]', 'record has missing or extra fields');
  const a = await check(record.asked, trust), r = await check(record.reviewed, trust);
  need(a.topic === r.topic, 'the two answers are about different topics');
  need(canon(record.asked.view.body.slots) === canon(record.reviewed.view.body.slots), 'the two people were given different rulebooks');
  need(r.role === trust.reviewers[a.topic], 'the reviewer does not hold the reviewing role');
  need(a.person !== r.person && canon(a.key) !== canon(r.key), 'nobody may review their own request');
  for (const [f, v] of Object.entries(a.facts)) need(r.facts[f] === v, `the reviewer decided on a different value for ${f}`);

  // The reviewer, not the assistant, signs. The signature covers both answers exactly as they were given.
  const d = await signed(record.decision, r.key, 'decision', ['asked', 'reviewed', 'outcome']);
  need(d.asked === await digest(record.asked) && d.reviewed === await digest(record.reviewed), 'the signature is for a different case');
  need(['approved', 'declined'].includes(d.outcome), 'decision is malformed');
  need(d.outcome === 'declined' || (r.answer === 'allowed' && r.standing === 'final'), 'approved although the full rules do not allow it');

  // Slots opened to the reviewer but not to the asker must have been covered by a notice.
  const hidden = record.reviewed.opened.filter((o) => !record.asked.view.body.open.includes(o.slot)).map((o) => o.rule.id);
  need(!hidden.length || record.asked.view.body.notice, 'the asker was told nothing was hidden, but something was');
  return { outcome: d.outcome, askedBy: a.person, decidedBy: r.person, hidden, changedByHiddenRule: a.answer !== r.answer };
}
