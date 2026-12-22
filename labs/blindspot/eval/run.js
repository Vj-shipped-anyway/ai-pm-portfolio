// node eval/run.js dev|test   Measures the local model on the lending questions, before and after screening.
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { topics } from '../rulebook.js';
import { propose, screen } from '../intake.js';
const split = process.argv[2] ?? 'dev';
const cases = JSON.parse(readFileSync(new URL('lending_questions.json', import.meta.url)))[split];
const t = topics[0], names = [...new Set(t.rules.filter((r) => r.readers.includes(t.asker)).flatMap((r) => r.when.map((c) => c[0])))];
const n = { questions: cases.length, stated: 0, unstated: 0, right: 0, wrong: 0, invented: 0, notFound: 0, droppedRight: 0, droppedWrong: 0, allCorrect: 0, failed: 0 };
const rows = [];
for (const c of cases) {
  const started = Date.now();
  let raw = {};
  try { raw = await propose(c.q, names); } catch (e) { n.failed++; raw = {}; console.error(c.q, e.message); }
  const { kept, dropped } = screen(c.q, names, raw);
  let clean = true;
  for (const f of names) {
    const stated = f in c.facts, got = kept[f]?.value;
    stated ? n.stated++ : n.unstated++;
    if (f in dropped) (stated && raw[f].value === c.facts[f]) ? n.droppedRight++ : n.droppedWrong++;
    if (got === undefined) { if (stated) { n.notFound++; clean = false; } }
    else if (!stated) { n.invented++; clean = false; }
    else if (got === c.facts[f]) n.right++;
    else { n.wrong++; clean = false; }
  }
  if (clean) n.allCorrect++;
  rows.push({ q: c.q, want: c.facts, kept, dropped, raw, clean, ms: Date.now() - started });
}
const ms = rows.map((r) => r.ms).sort((a, b) => a - b);
const summary = { split, model: process.env.BLINDSPOT_MODEL_NAME ?? 'unknown', ...n, medianMs: ms[ms.length >> 1] };
mkdirSync(new URL('results/', import.meta.url), { recursive: true });
writeFileSync(new URL(`results/${process.argv[3] ?? split}.json`, import.meta.url), JSON.stringify({ summary, rows }, null, 1) + '\n');
console.log(summary);
for (const r of rows.filter((r) => !r.clean)) console.log('-', r.q, '\n   want', JSON.stringify(r.want), '\n   kept', JSON.stringify(Object.fromEntries(Object.entries(r.kept).map(([k, v]) => [k, v.value]))), Object.keys(r.dropped).length ? 'dropped ' + JSON.stringify(r.dropped) : '');
