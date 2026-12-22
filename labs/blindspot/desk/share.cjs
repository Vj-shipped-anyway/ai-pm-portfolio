// Build the edition that is safe to share: ten past loans, coarse and without identifiers, and 2027 as monthly totals only.
//   node desk/share.cjs OUT_DIR
// Checks that rounding changes no verdict and that Claude's recorded answers still point at the same figures.
const fs = require("fs"), path = require("path"), { refinance, breakEven } = require("./engine.js"), { register } = require("./casefile.js");
const out = process.argv[2], get = n => JSON.parse(fs.readFileSync(path.join(__dirname, "data", n + ".json"))), meta = get("meta"), ten = get("ten");
const two = (v, n = 2) => v == null ? v : +v.toPrecision(n), month = d => d && d.slice(0, 8) + "15";
const KEEP = ["id", "kind", "sites", "split", "status", "special", "modified", "flood", "seen", "set", "repaid"];

const past = get("past").filter(p => meta.ten.includes(p.id)).map(p => coarse(p, 2) || coarse(p, 3) || (() => { throw new Error(`${p.id}: rounding changes what the file says`); })());

function coarse(p, digits) {
  const q = { shared: true, state: null, ...Object.fromEntries(KEEP.map(k => [k, p[k]])) };
  for (const k of ["owed", "value", "value0", "noi", "noi0", "sqft", "units"]) q[k] = two(p[k], digits);
  for (const k of ["due", "at", "value_on", "noi_to", "tenant_to"]) q[k] = month(p[k]);
  for (const k of ["occ", "occ0", "tenant"]) q[k] = two(p[k]);
  for (const k of ["dscr", "dscr0"]) q[k] = p[k] == null ? null : +p[k].toFixed(1);
  for (const k of ["loan_rate", "market"]) q[k] = p[k] == null ? null : +p[k].toFixed(3);
  q.built = p.built && `${Math.floor(p.built / 10) * 10}s`;
  q.hist = p.hist.map(h => [month(h[0]), two(h[1], digits), two(h[2]), null, null, 0]);
  q.end = { what: p.end.what, loss: two(p.end.loss) };
  const side = l => refinance(l, l.market).coverage >= 1, names = l => register(l, true).items.map(f => f.label).join("|");
  return side(p) === side(q) && names(p) === names(q) ? q : null;
}

const due = get("due").map(l => ({ l, be: breakEven(l), m: +l.due.slice(5, 7) - 1 })).filter(x => x.be), months = Array(12).fill(0);
due.forEach(x => months[x.m]++);
const at = [];
for (let i = 0; i <= 140; i++) {
  const rate = .03 + i * .0005, r = { covered: 0, owed: 0, short: 0, month: Array(12).fill(0) };
  for (const { l, be, m } of due) if (be.rate !== null && be.rate >= rate) { r.covered++; r.month[m]++; } else { r.owed += l.owed; r.short += refinance(l, rate).gap; }
  r.owed = +r.owed.toPrecision(4); r.short = +r.short.toPrecision(4); at.push(r);
}
fs.mkdirSync(path.join(out, "data"), { recursive: true });
for (const f of ["index.html", "app.js", "casefile.js", "engine.js"]) fs.copyFileSync(path.join(__dirname, f), path.join(out, f));
const save = (n, v) => fs.writeFileSync(path.join(out, "data", n + ".json"), JSON.stringify(v));
save("past", past); save("ten", ten); save("meta", { ...meta, shared: true, wall_table: { known: due.length, months, at } });
const text = fs.readFileSync(path.join(out, "data/past.json"), "utf8");
if (/"(?:cik|acc|asset|state":"|name|address)/.test(text)) throw new Error("an identifier got through");
console.log(`shared edition: ${past.length} past loans, ${due.length} loans due in 2027 as totals only`);
