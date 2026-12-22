// Opens the desk in a real browser at desktop and phone width with a stand-in for Claude, then checks what the page
// says each way Claude can fail. Needs Playwright:  node test/browser.cjs [screenshot folder] [page folder]
const { chromium } = require("playwright"), http = require("http"), fs = require("fs"), path = require("path");
const root = process.argv[3] || path.join(__dirname, "../desk"), OUT = process.argv[2] || "/tmp", T = { ".html": "text/html", ".js": "text/javascript", ".json": "application/json" };
const srv = http.createServer((q, r) => { const p = path.join(root, q.url.split("?")[0] === "/" ? "index.html" : q.url.split("?")[0]); if (!fs.existsSync(p)) { r.writeHead(404); return r.end(); } r.writeHead(200, { "content-type": T[path.extname(p)] }); r.end(fs.readFileSync(p)); }).listen(0);
// a stand-in for Claude: it calls each tool once, then answers with one typed number so the red mark shows
const fake = () => { const s = async () => ({ text: "" }); s.limits = async () => ({ tools: { maxCount: 8 } });
  s.json = async (input, o) => { window.__prompt = input; const out = []; for (const t of o.tools) out.push(await t.execute(t.name === "retest_new_loan" ? { rate_percent: 8, income_change_percent: -10 } : { topic: "flood" })); window.__tools = out;
    return { call: "not_on_time", chance_repaid: 34, headline: "Income of {f7} supports a new loan of only {f22}.", because: ["Occupancy is {f12}.", "Rates rose by 3% since."], against: ["The owner is {f19}."], missing: ["A new valuation."], recognised: false }; };
  window.claude = { use: async () => s }; };
(async () => { const b = await chromium.launch(), port = srv.address().port, errs = [];
  for (const [w, h] of [[1280, 900], [390, 844]]) { const p = await b.newPage({ viewport: { width: w, height: h } }); await p.addInitScript(fake); p.on("pageerror", e => errs.push(w + " " + e.message)); p.on("console", m => m.type() === "error" && !/fonts|ERR_/.test(m.text()) && errs.push(w + " " + m.text()));
    const wide = async n => { const o = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth); if (o > 0) errs.push(`${w} ${n} overflow ${o}`); };
    await p.goto(`http://localhost:${port}/`); await p.waitForSelector("#facts div"); await p.waitForSelector("#work:not([disabled])"); await p.screenshot({ path: `${OUT}/s-${w}-1.png` }); await wide("call");
    await p.click("#work"); await p.waitForSelector(".callout"); await p.click(".fig"); await p.screenshot({ path: `${OUT}/s-${w}-2.png`, fullPage: true }); await p.mouse.click(5, 5);
    await p.click("#no"); await p.waitForSelector("#again"); await p.waitForTimeout(700); await p.screenshot({ path: `${OUT}/s-${w}-3.png` }); await wide("ending");
    await p.click("[data-view=due]"); await p.waitForTimeout(300); await p.screenshot({ path: `${OUT}/s-${w}-4.png` }); await wide("due"); if (await p.isVisible("#send")) { await p.click("#send"); await p.waitForSelector("#brief .callout"); }
    await p.click("[data-view=proof]"); await p.waitForTimeout(200); await p.screenshot({ path: `${OUT}/s-${w}-5.png`, fullPage: true }); await wide("proof");
    if (w > 1000) console.log((await p.evaluate(() => window.__tools.join("\n---\n"))).slice(0, 1800)); await p.close(); }
  // every way Claude can be missing or fail: the page must say so in words and stay usable
  const FAIL = [["no claude", null, "not reachable"], ["never connects", "wait", "Connecting to Claude"], ["not_granted", "not_granted", "permission"], ["rate_limited", "rate_limited", "usage limit"],
    ["refused", "refused", "declined"], ["session_expired", "session_expired", "Sign in"], ["sampling_disabled", "sampling_disabled", "not available on this account"], ["unknown", "boom", "Something went wrong"], ["wrong shape", "shape", "wrong shape"], ["stopped", "hang", "Stopped"]];
  await Promise.all(FAIL.map(async ([name, mode, words]) => {
    const p = await b.newPage(); p.on("pageerror", e => errs.push(name + " " + e.message));
    await p.addInitScript(mode => { if (!mode) return;
      const s = { limits: async () => ({ tools: {} }), json: (t, o) => mode === "shape" ? Promise.resolve({ hello: 1 }) : mode === "hang" ? new Promise((_, no) => o.signal.addEventListener("abort", () => no({ code: "cancelled" }))) : Promise.reject({ code: mode }) };
      window.claude = { use: () => mode === "wait" ? new Promise(() => {}) : Promise.resolve(s) }; }, mode);
    await p.goto(`http://localhost:${port}/`); await p.waitForSelector("#facts div");
    if (mode && mode !== "wait") { await p.click("#work:not([disabled])"); if (mode === "hang") await p.click("#stop"); }
    try { await p.waitForFunction(w => document.getElementById("after").innerText.includes(w), words, { timeout: 5000 }); } catch { errs.push(`${name}: page said "${(await p.innerText("#after")).slice(0, 200)}"`); }
    if (["rate_limited", "not_granted", "shape", "hang", "boom"].includes(mode) && await p.isDisabled("#work")) errs.push(name + ": cannot try again");
    await p.click("#yes"); await p.waitForSelector("#again"); await p.close(); }));
  // hostile and awkward answers: nothing runs, nothing widens the page, no verdict on a live loan
  const p = await b.newPage({ viewport: { width: 390, height: 844 } }); p.on("pageerror", e => errs.push("hostile " + e.message));
  await p.addInitScript(() => { const s = { limits: async () => ({}), json: async () => ({ call: "repaid", chance_repaid: null, headline: "<img src=x onerror=window.bad=1>" + "x".repeat(5000), because: ["{f999} and {f1}{f2}", null, { a: 1 }, "It halved"], against: "no", missing: [] }) }; window.claude = { use: async () => s }; });
  await p.goto(`http://localhost:${port}/`); await p.click("#work:not([disabled])"); await p.waitForSelector("#memo .callout");
  const seen = await p.innerText("#memo"); if (await p.evaluate(() => window.bad)) errs.push("script ran"); if (/object Object|\bnull\b|estimate of repayment/.test(seen)) errs.push("raw values shown: " + seen.replace(/x+/g, "x").slice(0, 500));
  if (await p.evaluate(() => document.documentElement.scrollWidth > innerWidth)) errs.push("long answer widens the page");
  for (let i = 0; i < 10; i++) { await p.click(i % 2 ? "#yes" : "#no"); if (i < 9) await p.click("#again"); }
  await p.waitForSelector("#score"); console.log((await p.innerText("#score")).split("\n").slice(0, 9).join(" | ")); await p.screenshot({ path: `${OUT}/s-score.png` });
  await p.click("[data-view=due]");
  if (await p.isVisible("#send")) { await p.click("#send"); await p.waitForSelector("#brief .callout"); if (/calls it/.test(await p.innerText("#brief"))) errs.push("verdict on a live loan");
    await p.evaluate(() => { const r = document.getElementById("rate"); r.value = 9; r.dispatchEvent(new Event("input")); }); if (!/out of date/.test(await p.innerText("#brief"))) errs.push("old answer not marked"); }
  await p.close();
  console.log("failure states checked", FAIL.length);
  console.log("errors", errs); process.exitCode = errs.length ? 1 : 0; await b.close(); srv.close(); })();
