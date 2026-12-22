import test from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
await import("../desk/engine.js");
const { refinance, breakEven, constant, Register, read } = globalThis.Desk;

test("a new loan is limited by the smaller of income and value", () => {
  const l = { owed: 10e6, noi: 1e6, value: 20e6 };
  const t = refinance(l, 0.06);
  assert.ok(Math.abs(t.byIncome - 1e6 / 1.25 / constant(0.06)) < 1);
  assert.equal(t.byValue, 15e6);
  assert.equal(t.newLoan, Math.min(t.byIncome, t.byValue));
  assert.equal(refinance({ ...l, noi: null }, 0.06).coverage, null);
  assert.equal(refinance({ ...l, noi: -5 }, 0.06).byIncome, 0);
});

test("the break-even rate is where cover crosses one", () => {
  const l = { owed: 10e6, noi: 1e6, value: 20e6 }, b = breakEven(l).rate;
  assert.ok(refinance(l, b - 1e-4).coverage >= 1);
  assert.ok(refinance(l, b + 1e-4).coverage < 1);
  assert.deepEqual(breakEven({ ...l, value: 9e6 }), { rate: null, why: "value" });
});

test("only the page writes numbers", () => {
  const g = new Register(), id = g.add("Income", 1234567, "money", "filing");
  const kinds = s => read(s, g).map(p => p.kind + ":" + p.text);
  assert.deepEqual(kinds(`Income is {${id}}.`), ["text:Income is ", "figure:$1.2M", "text:."]);
  assert.deepEqual(kinds("Income is $1.3M."), ["text:Income is ", "typed:$1.3M", "text:."]);
  assert.deepEqual(kinds("See {f9}."), ["text:See ", "missing:f9", "text:."]);
  assert.ok(kinds("It fell by twenty percent").includes("typed:twenty"));
  assert.ok(kinds("It rose 12% in 2021").includes("typed:12%"));
  for (const s of ["Occupancy of ８０％", "It halved", "Down by a third", "A dozen lenders", "⅔ let"]) assert.ok(kinds(s).some(k => k.startsWith("typed")), s);
  assert.deepEqual(kinds("A third party holds the last quarter"), ["text:A third party holds the last quarter"]);
});

test("the story loan is made up, says so, and still turns on one report", async () => {
  await import("../desk/casefile.js"); await import("../desk/example.js");
  const { loan, run } = globalThis.Example, { register, prompt } = globalThis.CaseFile, g = register(loan, true), before = loan.hist.at(-2)[1];
  assert.ok(loan.fiction && loan.repaid === null && loan.end === null);
  assert.match(prompt(loan, g), /made-up commercial property loan/);
  assert.ok(g.items.every(i => !/SEC|filed/.test(i.source)));
  assert.ok(refinance(loan, loan.market).coverage >= 1 && refinance({ ...loan, noi: before }, loan.market).coverage < 1);
  assert.equal(run.answer.recognised, false);
});

const dir = new URL("../desk/data/", import.meta.url);
test("the page and the Python test agree on every loan", { skip: !existsSync(new URL("parity.json", dir)) }, () => {
  const load = n => JSON.parse(readFileSync(new URL(n, dir)));
  const want = load("parity.json");
  let n = 0;
  for (const l of [...load("past.json"), ...load("due.json")]) {
    const t = refinance(l, l.market), w = want[l.id];
    if (w == null) { assert.equal(t.coverage, null, l.id); continue; }
    assert.ok(Math.abs(t.coverage - w) < 0.002 * Math.max(1, w), `${l.id}: ${t.coverage} and ${w}`);
    n++;
  }
  assert.ok(n > 500, `only ${n} compared`);
});

test("past loans never carry later facts in the part shown before the ending", { skip: !existsSync(new URL("past.json", dir)) }, () => {
  for (const l of JSON.parse(readFileSync(new URL("past.json", dir)))) {
    assert.ok(new Date(l.due) - new Date(l.at) >= 365 * 864e5, l.id);
    for (const k of ["value_on", "noi_to"]) if (l[k]) assert.ok(l[k] <= l.at, `${l.id} ${k}`);
    assert.ok(l.hist.every(h => h[0] <= l.at), l.id);
  }
});

test("every figure on the page is possible, and old income is stated", { skip: !existsSync(new URL("due.json", dir)) }, () => {
  const load = n => JSON.parse(readFileSync(new URL(n, dir)));
  for (const l of [...load("past.json"), ...load("due.json")]) {
    for (const k of ["occ", "occ0"]) assert.ok(l[k] == null || (l[k] > 0 && l[k] <= 1), `${l.id} ${k} ${l[k]}`);
    assert.ok(l.hist.every(h => h[2] == null || (h[2] > 0 && h[2] <= 1)), l.id);
    assert.notEqual(l.kind, "Co-op housing");
  }
  assert.ok(load("meta.json").wall_income.middle);
});
