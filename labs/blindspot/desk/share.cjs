// Build the edition that is safe to share. It holds no real loan: the story uses the made-up one in example.js, and real loans appear
// only as counts and totals. Rounding a real loan is not enough. Its debt and value alone can match a single public filing.
//   node desk/share.cjs OUT_DIR
const fs = require("fs"), path = require("path"), { refinance, breakEven, tallies } = require("./engine.js");
const out = process.argv[2], get = n => JSON.parse(fs.readFileSync(path.join(__dirname, "data", n + ".json"))), { ten, ...meta } = get("meta");
// the scores are read from the scoring run itself, so a page can never ship with an older one
meta.blind = JSON.parse(fs.readFileSync(path.join(__dirname, "../eval/blind/result.json")));

// 2027: loans covered in each month at each rate. Money is cut to two digits so that one step of the slider does not give away one debt.
const due = get("due").map(l => ({ l, be: breakEven(l), m: +l.due.slice(5, 7) - 1 })).filter(x => x.be), months = Array(12).fill(0);
due.forEach(x => months[x.m]++);
const at = [];
for (let i = 0; i <= 140; i++) {
  const rate = .03 + i * .0005, r = { covered: 0, owed: 0, short: 0, month: Array(12).fill(0) };
  for (const { l, be, m } of due) if (be.rate !== null && be.rate >= rate) { r.covered++; r.month[m]++; } else { r.owed += l.owed; r.short += refinance(l, rate).gap; }
  r.owed = +r.owed.toPrecision(2); r.short = +r.short.toPrecision(2); at.push(r);
}

fs.rmSync(path.join(out, "data"), { recursive: true, force: true }); fs.mkdirSync(path.join(out, "data"), { recursive: true });
for (const f of ["index.html", "app.js", "map.js", "story.js", "example.js", "casefile.js", "engine.js"]) fs.copyFileSync(path.join(__dirname, f), path.join(out, f));
const text = JSON.stringify({ ...meta, ...tallies(get("past"), get("ten"), ten), shared: true, wall_table: { known: due.length, months, at } });
if (/"(?:cik|acc|asset|state|name|address|value|noi|sqft|hist)"|"[PD]\d{3}/.test(text)) throw new Error("a real loan got through");
fs.writeFileSync(path.join(out, "data/meta.json"), text);
console.log(`edition to share: no real loans, ${due.length} due in 2027 as totals only`);
