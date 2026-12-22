// Try the page's prompt and tools by hand, outside the page.
//   node eval/play.cjs LOAN_ID ["question"]            prints what Claude is sent
//   node eval/play.cjs LOAN_ID --tools '[["retest_new_loan",{"rate_percent":8}],...]' --answer answer.json ["question"]
//                                                      runs the tools, then shows the answer as the page would
const fs = require("fs"), path = require("path"), vm = require("vm"), D = require("../desk/engine.js"), C = require("../desk/casefile.js"), Example = require("../desk/example.js");
// the made-up story loan, P000, works without the loan files
const data = n => { const p = path.join(__dirname, "../desk/data", n + ".json"); return fs.existsSync(p) ? JSON.parse(fs.readFileSync(p)) : []; }, past = [Example.loan, ...data("past")];
const [id, ...rest] = process.argv.slice(2), opt = k => { const i = rest.indexOf(k); return i < 0 ? null : rest.splice(i, 2)[1]; };
const calls = opt("--tools"), answer = opt("--answer"), question = rest[0], loan = [...past, ...data("due")].find(l => l.id === id);
// tools() lives with the page code; lift just that function out so there is one copy of it
const src = fs.readFileSync(path.join(__dirname, "../desk/app.js"), "utf8"), a = src.indexOf("function tools("), b = src.indexOf("const WHY =");
const box = { ...D, ...C, rate: data("meta").market, Math, Date, Object, String, Error }; vm.createContext(box); vm.runInContext(src.slice(a, b), box);
const g = C.register(loan, id[0] === "P"), text = C.prompt(loan, g, question), tools = box.tools(loan, g, () => {});
if (!calls && !answer) { console.log(text, "\n\nTOOLS\n" + tools.map(t => `${t.name}: ${t.description} ${JSON.stringify(t.inputSchema || {})}`).join("\n")); process.exit(); }
for (const [n, i] of JSON.parse(calls || "[]")) console.log(`> ${n}\n${tools.find(t => t.name === n).execute(i || {})}\n`);
if (answer) { const m = JSON.parse(fs.readFileSync(answer)); for (const s of [m.headline, ...m.because, ...m.against, ...m.missing]) console.log("- " + D.read(s, g).map(p => p.kind === "figure" ? `[${p.text}]` : p.kind === "text" ? p.text : `<<TYPED ${p.text}>>`).join("")); }
