const $ = id => document.getElementById(id);
const { refinance, breakEven, tallies, show, read } = Desk;
const { when, months, place, register, unseen, RULES, prompt } = CaseFile;
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => "&#" + c.charCodeAt(0) + ";");
const store = { get: k => { try { return JSON.parse(localStorage.getItem(k)); } catch { return null; } }, set: (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* private window */ } } };
const ENDS = {
  paid: "Repaid on time", paid_late: "Not on time: repaid late", extended: "Not on time: the due date was moved",
  still_unpaid: "Not on time: still unpaid after the due date", sold_or_loss: "Not on time: closed with a loss, a sale or a settlement",
};
const ended = e => e.what !== "sold_or_loss" ? ENDS[e.what] : e.loss > 0 ? "Not on time: closed with a loss" : "Closed by a sale or settlement, with no loss recorded";
let past = [], due = [], meta = {}, sample = null, link = "waiting", cur = null, chosen = null, rate = 0.065, ten = {}, played = store.get("plays4") || [], runs = store.get("runs") || [];
let facts = new Map(), working = null;

const LINK = { // what the page knows about reaching Claude
  waiting: "Connecting to Claude. This can take a minute. You can make your own call while you wait.",
  outside: "Claude is not reachable from this view. Sign in to Claude and open this page there. Everything except Claude's part works without it.",
  off: "Claude is not available on this account. Everything except Claude's part works without it.",
};
const cell = (t, v) => `<div><b>${esc(v)}</b><span>${esc(t)}</span></div>`;
const f = (v, u) => v == null ? "Not filed" : show[u](v);

function detail(el, l, extra = "") {
  const t = refinance(l, l.id[0] === "D" ? rate : l.market), max = Math.max(l.owed || 0, t.byIncome || 0, t.byValue || 0) || 1;
  const bar = (n, v, c = "") => `<div class="bar ${c}"><span>${n}<b>${f(v, "money")}</b></span><i style="width:${v ? v / max * 100 : 0}%"></i></div>`;
  el.innerHTML = `<div><h2>${t.coverage == null ? "The filings do not say enough to test a new loan" : t.coverage >= 1 ? "A new loan would cover the debt" : `A new loan would fall ${f(t.gap, "money")} short`}</h2>
   <p class="small">At ${show.rate(t.rate)}, with income at 1.25 times the payments and the loan at 75% of value or less. Those two limits are common settings, not regulation.</p>
   ${bar("Debt owed" + (l.split ? " (whole loan, inferred)" : ""), l.owed)}${bar("Most a new loan would lend on income", t.byIncome, "over")}${bar("Most a new loan would lend on value", t.byValue, "over")}${extra}</div>
   <div><h2>Income and occupancy since the loan was made</h2>${chart(l)}<h3>What this file cannot tell anyone</h3><ul class="small">${unseen(l).map(x => `<li>${esc(x)}</li>`).join("")}</ul></div>`;
}

function chart(l) {
  const h = l.hist.filter(x => x[1] != null || x[2] != null);
  if (h.length < 3) return `<p class="small">Too few filings to draw.</p>`;
  const W = 520, H = 190, t0 = +new Date(h[0][0]), t1 = +new Date(h.at(-1)[0]), top = Math.max(...h.map(x => x[1] || 0), l.noi0 || 0) * 1.1 || 1;
  const x = d => 4 + (new Date(d) - t0) / (t1 - t0) * (W - 8), line = (i, m) => h.filter(p => p[i] != null).map((p, k) => (k ? "L" : "M") + x(p[0]).toFixed(1) + " " + (H - 26 - p[i] / m * (H - 40)).toFixed(1)).join("");
  const last = h.at(-1), hide = l.id[0] === "P" && !l.open;
  return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Yearly income and occupancy over time" style="width:100%;height:auto;margin-bottom:4px">
   <path d="M4 ${H - 26}H${W - 4}" stroke="currentColor" opacity=".35"/><path d="${line(1, top)}" fill="none" stroke="#b3200f" stroke-width="4" stroke-linejoin="round"/><path d="${line(2, 1.1)}" fill="none" stroke="currentColor" stroke-width="2.5" stroke-dasharray="2 5" stroke-linecap="round"/>
   <text x="4" y="${H - 7}" font-size="13" fill="currentColor">${hide ? "loan made" : when(h[0][0])}</text><text x="${W - 4}" y="${H - 7}" font-size="13" text-anchor="end" fill="currentColor">${hide ? "a year before it is due" : when(last[0])}</text></svg>
   <p class="small"><b style="color:#b3200f">Solid: yearly income</b>, latest ${f(l.noi, "money")}. <b>Dotted: occupancy</b>, latest ${f(l.occ, "pct")}.</p>`;
}

// ---------- the building ----------
function building(l, tenant) { // tenant: "lit" or "dark" picks out the largest tenant's share of the windows
  const low = ["Retail", "Industrial", "Warehouse", "Self storage", "Manufactured homes"].includes(l.kind), size = l.sqft || (l.units || 100) * 700;
  const rows = low ? (l.kind === "Retail" ? 2 : 1) : Math.max(5, Math.min(14, Math.round(Math.log2(size / 9000) * 1.9))), cols = low ? 11 : l.kind === "Apartments" ? 7 : 6;
  const w = low ? 400 : 190 + cols * 6, cw = w / cols, ch = low ? 46 : 24, h = rows * ch + (low ? 34 : 46), x = 230 - w / 2, y = 380 - h, lit = Math.round((l.occ ?? 0) * rows * cols);
  let seed = 0; for (const c of l.id) seed = seed * 31 + c.charCodeAt(0) >>> 0;
  const order = [...Array(rows * cols).keys()].map(i => [(Math.imul(seed + i, 2654435761) >>> 0), i]).sort((a, b) => a[0] - b[0]).map(a => a[1]), on = new Set(order.slice(0, lit));
  const theirs = new Set(tenant ? [...on].sort((a, b) => b - a).slice(0, Math.round(l.tenant * rows * cols)) : []);
  let s = "";
  for (let i = 0; i < rows * cols; i++) { const cx = x + (i % cols) * cw, cy = y + 16 + Math.floor(i / cols) * ch;
    s += `<rect x="${(cx + cw * .2).toFixed(1)}" y="${cy.toFixed(1)}" width="${(cw * .6).toFixed(1)}" height="${ch * (low ? .62 : .58)}" fill="${theirs.has(i) ? (tenant === "dark" ? "#254b49" : "#f3a183") : on.has(i) ? "#fff3dc" : "#254b49"}"/>`; }
  const roof = l.kind === "Hotel" ? `<path d="M${x + w / 2 - 34} ${y - 34}h68v26h-68z" fill="#b3200f"/><text x="${x + w / 2}" y="${y - 15}" text-anchor="middle" font-size="17" font-weight="700" fill="#fff3dc">HOTEL</text><path d="M${x + w / 2 - 22} ${y - 8}v8m44 0v-8" stroke="#12302f" stroke-width="4"/>`
    : l.kind === "Retail" ? `<path d="M${x - 8} ${y + 8}h${w + 16}l-10 14h${-w + 4}z" fill="#b3200f"/>` : low ? "" : `<path d="M${x + w * .3} ${y}v-16h${w * .3}v16z" fill="#12302f"/><path d="M${x + w * .45} ${y - 16}v-34" stroke="#12302f" stroke-width="3"/>`;
  return `<svg viewBox="0 0 460 400"><circle cx="372" cy="118" r="46" fill="#fff3dc" opacity=".85"/><path d="M0 380V300h52v-46h44v70h40v-30h60v86zM300 380v-94h50v36h36v-70h40v52h34v76z" fill="#e08a6d"/>
   <path d="M${x + w} ${y + 12}l24 14V380h-24z" fill="#081a19"/><rect x="${x}" y="${y}" width="${w}" height="${h}" fill="#12302f"/>${roof}${s}<path d="M${x + w / 2 - 15} 380v-24h30v24z" fill="#fff3dc"/>
   <path d="M0 380h460v20H0z" fill="#12302f"/></svg>`;
}

// ---------- calling a past loan ----------
function next() {
  working?.abort(); working = null;
  const done = new Set(played.map(p => p.id)), set = meta.ten.find(id => !done.has(id)), left = past.filter(p => !done.has(p.id) && p !== cur);
  const close = left.filter(p => { const c = refinance(p, p.market).coverage; return p.owed > 5e6 && c > .75 && c < 1.35; }), pool = close.length ? close : left.length ? left : past;
  cur = set ? past.find(p => p.id === set) : pool[Math.floor(Math.random() * pool.length)];
  cur.open = false; cur.claude = null; drawCall(); $("skip").hidden = !!set;
}

function drawCall() {
  const l = cur, at = meta.ten.indexOf(l.id), all = meta.tests.sealed; $("building").innerHTML = building(l);
  $("callTitle").textContent = l.fiction ? "Will the owner repay on time?" : "Did the owner repay on time?";
  $("step").textContent = l.fiction ? "The made-up loan from the story" : (at < 0 ? "Open play" : `Loan ${at + 1} of ${meta.ten.length}`) + "";
  $("intro").textContent = l.fiction ? "No real loans are shown in this edition, because their figures can be traced to a building. Make your call, then have Claude work the same file live. Lit windows show the share occupied." : `A real ${l.kind === "Other" ? "commercial property" : l.kind.toLowerCase()} loan${l.shared ? "" : `, ${place(l)}`}. This is its file as it stood about a year before the full debt fell due. The ending is hidden. Across the ${all.tested} loans tested, ${Math.round(all.endings.paid / all.tested * 100)}% were repaid on time. Lit windows show the share occupied.`;
  $("facts").innerHTML = cell("still owed", f(l.owed, "money")) + cell("property value", f(l.value, "money")) + cell("yearly income", f(l.noi, "money")) + cell("income over debt payments", f(l.dscr, "times")) + cell("occupied", f(l.occ, "pct")) + cell(`rate on new loans, against ${f(l.loan_rate, "rate")} on this one`, f(l.market, "rate"));
  $("calls").querySelectorAll("#yes,#no").forEach(b => b.disabled = false); detail($("detail"), l); drawAfter();
}

function tally() {
  const n = played.length; if (!n) return "";
  const c = k => { const p = played.filter(x => x[k] != null); return p.length ? `${p.filter(x => x[k] === x.truth).length} of ${p.length}` : "none yet"; };
  return `<p class="small">In this browser so far, right calls: you ${c("you")}, Claude ${c("claude")}, the arithmetic ${c("rule")}. A few loans prove nothing either way. The sealed test is under How it did.</p>`;
}

const shape = (a, question) => { // whatever Claude sent back, as plain text the page can trust to draw
  const list = v => Array.isArray(v) ? v.filter(s => typeof s === "string" && s.trim()).map(s => s.slice(0, 600)).slice(0, 5) : [], c = a.chance_repaid;
  return { call: question ? null : a.call === "repaid", chance: !question && typeof c === "number" && c >= 0 && c <= 100 ? c : null, headline: a.headline.slice(0, 400), because: list(a.because), against: list(a.against), missing: list(a.missing), recognised: a.recognised === true };
};
function recorded(l) { // replay a saved run through the same tools, so its figures come from this file
  const r = ten[l.id]; if (!r) return null;
  if (!l.record) { const g = register(l, true), steps = [`Read ${g.items.length} figures from the file`], ts = tools(l, g, s => steps.push(s)); for (const [n, i] of r.calls) ts.find(t => t.name === n).execute(i || {}); l.record = { ...shape(r.answer), steps, g, saved: true }; }
  return l.record;
}
function score() {
  const p = meta.ten.map(id => played.find(x => x.id === id)); if (p.some(x => !x)) return "";
  const n = p.length, right = k => p.filter(x => x[k] === x.truth).length, yes = p.filter(x => x.truth).length, rows = [["You", right("you")], ["Claude", right("claude")], ["The refinance arithmetic", right("rule")], ['Saying "repaid" every time', yes]];
  return `<div class="callout" id="score"><p class="big">You called ${right("you")} of ${n}</p><table>${rows.map(([a, b]) => `<tr><td>${a}</td><td>${b} of ${n}</td></tr>`).join("")}</table><p class="small" style="margin-top:10px">These ten were picked by a rule set in advance: tested loans over $5M where the arithmetic was close. Ten loans are a game, not evidence.</p><div class="row"><button id="copyScore">Copy my score</button><button id="restart">Start the ten again</button></div></div>`;
}

function drawAfter() {
  const l = cur, box = $("after");
  if (l.open && l.fiction) {
    const said = l.claude || recorded(l), rule = refinance(l, l.market).coverage >= 1, say = b => b ? "Repaid on time" : "Not on time";
    box.innerHTML = `<p class="big">You said: ${say(l.you).toLowerCase()}</p><div class="verdicts"><div><b>${say(l.you)}</b>You</div><div><b>${say(said.call)}</b>${said.saved ? "Claude, recorded" : "Claude, live"}</div><div><b>${say(rule)}</b>The arithmetic</div></div>
     <p class="small">This loan is made up, so there is no ending to check against. How often Claude is right on real loans is under How it did.</p><div class="row"><button class="go" id="again">Start over</button></div><div class="out" id="memo" style="margin-top:20px"></div>`;
    $("again").onclick = () => { next(); $("yes").focus(); }; memo($("memo"), said); return;
  }
  if (l.open) {
    const said = l.claude || recorded(l), rule = refinance(l, l.market).coverage >= 1, say = b => b == null ? "No call" : b ? "Repaid on time" : "Not on time", mark = b => b === l.repaid ? "right" : "", tick = b => b == null ? "" : b === l.repaid ? "✓ " : "✗ ";
    box.innerHTML = `<p class="big">${ended(l.end)}</p><p>${l.end.what === "extended" ? "An extension can be harmless or agreed in advance. The filings do not say which." : l.end.what === "sold_or_loss" && !(l.end.loss > 0) ? "The servicer reported a disposal or a settlement, not an ordinary payoff. The rules written before the test count that as not on time." : ""}${l.end.loss > 0 ? `Recorded loss to the trust: ${show.money(l.end.loss)}.` : ""}</p>
     <div class="verdicts"><div class="${mark(l.you)}"><b>${tick(l.you)}${say(l.you)}</b>You</div><div class="${mark(said?.call)}"><b>${tick(said?.call)}${say(said?.call)}</b>${said?.saved ? "Claude, recorded" : "Claude"}</div><div class="${mark(rule)}"><b>${tick(rule)}${say(rule)}</b>The arithmetic</div></div>
     <p class="small">${!l.acc ? "Filing links and exact figures are in the owner's own copy." : `Check it yourself: <a href="https://www.sec.gov/Archives/edgar/data/${l.cik}/${l.acc}/" rel="noopener">the filing you saw</a> and <a href="https://www.sec.gov/Archives/edgar/data/${l.cik}/${l.end.acc}/" rel="noopener">the filing with the ending</a>, loan ${esc(l.asset)}.`}</p>${score() || tally()}
     <div class="row">${past.length > meta.ten.length || !score() ? `<button class="go" id="again">Next loan</button>` : ""}</div><div class="out" id="memo" style="margin-top:20px"></div>`;
    if ($("again")) $("again").onclick = () => { next(); $("yes").focus(); };
    if ($("score")) { $("restart").onclick = () => { played = played.filter(p => !meta.ten.includes(p.id)); store.set("plays4", played); next(); scrollTo(0, 0); }; $("copyScore").onclick = async e => { const b = e.target, p = meta.ten.map(id => played.find(x => x.id === id)), n = k => p.filter(x => x[k] === x.truth).length;
      try { await navigator.clipboard.writeText(`I called ten real commercial property loans, a year before they came due. Me: ${n("you")} of 10. Claude: ${n("claude")} of 10. The refinance arithmetic: ${n("rule")} of 10.`); b.textContent = "Copied"; } catch { b.textContent = "Copy was blocked"; } }; }
    if (said) memo($("memo"), said); return;
  }
  box.innerHTML = `<div class="row" style="justify-content:space-between;margin-bottom:12px"><h2 style="margin:0">Claude has the same file</h2><button class="go" id="work" ${sample ? "" : "disabled"}>${l.claude ? "Work it again" : "Have Claude work this loan"}</button></div>
   <p>${sample ? "Claude can test the loan under other rates and incomes, look up how earlier loans like it ended, and read the lending rules. It points at figures and this page fills in the numbers. A number it types on its own turns red." : LINK[link]}${ten[l.id] ? " A recorded call by Claude Opus shows after yours." : ""}</p><div class="out" id="memo" aria-live="polite"></div>${l.fiction ? "" : tally()}`;
  $("work").onclick = () => work(l, $("memo"), $("work")); if (l.claude) memo($("memo"), l.claude);
}

function call(b) {
  const l = cur; l.you = b; l.open = true; working?.abort();
  if (!l.fiction) played = [...played.filter(p => p.id !== l.id), { id: l.id, you: b, claude: (l.claude || recorded(l))?.call ?? null, rule: refinance(l, l.market).coverage >= 1, truth: l.repaid }].slice(-500);
  store.set("plays4", played); $("calls").querySelectorAll("#yes,#no").forEach(x => x.disabled = true); detail($("detail"), l); drawAfter(); const head = $("after").querySelector(".big"); head.tabIndex = -1; head.focus({ preventScroll: true });
  $("after").parentElement.scrollIntoView({ block: "start", behavior: matchMedia("(prefers-reduced-motion:reduce)").matches ? "auto" : "smooth" });
}

// ---------- Claude ----------
function tools(l, g, note) {
  const give = (from, head) => `${head}\n${g.list(from)}`;
  return [{
    name: "retest_new_loan", description: "Re-run the refinance arithmetic for this loan under a different interest rate, income change or value change. Returns new figures with ids.",
    inputSchema: { type: "object", properties: { rate_percent: { type: "number", description: "New interest rate in percent, 2 to 15" }, income_change_percent: { type: "number" }, value_change_percent: { type: "number" } } },
    execute(i) {
      const r = i.rate_percent == null ? (l.id[0] === "D" ? rate : l.market) : Math.min(15, Math.max(2, +i.rate_percent)) / 100, c = { noi: Math.max(-1, (+i.income_change_percent || 0) / 100), value: Math.max(-1, (+i.value_change_percent || 0) / 100) };
      const t = refinance(l, r, c), at = g.items.length, tag = ` if rate is ${show.rate(r)}, income ${show.change(c.noi)}, value ${show.change(c.value)}`, src = "Worked out by this page" + tag;
      note(`Tested a new loan at ${show.rate(r)}${c.noi ? `, income ${show.change(c.noi)}` : ""}${c.value ? `, value ${show.change(c.value)}` : ""}`);
      g.add("Assumed rate" + tag, r, "rate", src); g.add("Assumed income change" + tag, c.noi, "change", src); g.add("Assumed value change" + tag, c.value, "change", src);
      g.add("New loan as a share of the debt" + tag, t.coverage, "pct", src); g.add("Shortfall" + tag, t.gap, "money", src);
      return give(at, t.coverage == null ? "The filings do not hold enough to run this." : `The tighter limit is ${t.limit}.`);
    },
  }, {
    name: "earlier_loans_like_this", description: "How earlier loans in these filings ended, counting only endings already known at this file's date. Returns counts with ids for all kinds and for this property kind.",
    execute() {
      const [known, bad, like, likeBad] = l.seen, at = g.items.length, src = "Counted by this page from past loans with every figure";
      note("Looked up how earlier loans ended");
      if (!known) return "No endings are known yet at this file's date. That is a gap in the records, not a sign that all was well.";
      for (const [n, c, b] of [["Earlier loans, all kinds", known, bad], [`Earlier ${l.kind.toLowerCase()} loans`, like, likeBad]]) { g.add(n, c, "count", src); g.add(n + ", not repaid on time", b, "count", src); }
      return give(at, like < 30 ? "Fewer than 30 of this kind, so treat that count as weak evidence." : "Counts:");
    },
  }, {
    name: "lending_rules", description: "Published US bank lending guidance on one topic. Rules apply to banks, not to these trusts.", inputSchema: { type: "object", properties: { topic: { type: "string", enum: Object.keys(RULES) } }, required: ["topic"] },
    execute(i) { note(`Read the guidance on ${String(i.topic).replaceAll("_", " ")}`); if (!RULES[i.topic]) throw new Error("No such topic"); return RULES[i.topic]; },
  }];
}

const WHY = { not_granted: "Claude does not have permission to run on this page. Press the button again and choose allow, or reload the page if no question appears.", rate_limited: "Claude is at its usage limit for now. Try again later.", refused: "Claude declined this one.", session_expired: "Sign in to Claude again, then retry.", invalid_json: "Claude's answer came back in the wrong shape. Try again.", sampling_disabled: LINK.off, slow: "Claude took more than five minutes, so this page stopped it. Try again." };

async function work(l, el, button, question) {
  working?.abort(); const ctl = working = new AbortController(), g = register(l, l.id[0] === "P", l.id[0] === "D" ? rate : l.market), steps = [], began = Date.now();
  let late = false;
  const draw = () => el.innerHTML = `<ul class="trace">${steps.map(s => `<li>${esc(s)}</li>`).join("")}<li>Claude is working: <span class="secs">0</span> seconds. Most answers take under two minutes.</li></ul><button id="stop">Stop</button>`;
  const paint = () => { draw(); $("stop").onclick = () => ctl.abort(); }, note = s => { steps.push(s); if (!ctl.signal.aborted) paint(); };
  const clock = setInterval(() => { const s = Math.round((Date.now() - began) / 1000), e = el.querySelector(".secs"); if (e) e.textContent = s; if (s > 300) { late = true; ctl.abort(); } }, 1000);
  button.disabled = true; steps.push(`Read ${g.items.length} figures from the file`); paint();
  try {
    const canTool = (await sample.limits().catch(() => null))?.tools, text = prompt(l, g, question), opts = { signal: ctl.signal, modelTier: "complex", ...(canTool ? { tools: tools(l, g, note) } : {}) };
    const a = await sample.json(text, opts);
    if (ctl.signal.aborted) return;
    if (!a || typeof a !== "object" || typeof a.headline !== "string" || !a.headline.trim() || (!question && !["repaid", "not_on_time"].includes(a.call))) throw { code: "invalid_json" };
    const res = { ...shape(a, question), steps, g, rate: question ? rate : null };
    runs = [...runs, { loan: l.id, at: new Date().toISOString(), question: question || null, answer: a, figures: g.items.map(x => [x.id, x.label, x.value]), steps }].slice(-100); store.set("runs", runs);
    if (question) { l.brief = res; memo(el, res); } else { l.claude = res; if (cur === l) drawAfter(); }
  } catch (e) {
    const code = late ? "slow" : e?.code;
    el.innerHTML = code === "cancelled" || (ctl.signal.aborted && !late) ? "<p>Stopped. Nothing was saved.</p>" : `<div class="callout"><p style="margin:0"><b>No answer from Claude.</b> ${esc(WHY[code] || "Something went wrong on the way. Try again.")}</p>${code && !WHY[code] ? `<p class="small" style="margin:8px 0 0">Code: ${esc(code)}</p>` : ""}</div>`;
    if (code === "sampling_disabled") { sample = null; link = "off"; }
  } finally { clearInterval(clock); button.disabled = !sample; if (working === ctl) working = null; }
}

function prose(s, g) {
  return read(s, g).map(p => p.kind === "text" ? esc(p.text) : p.kind === "figure" ? `<button class="fig" data-f="${facts.set(p.fact, p.fact) && [...facts.keys()].indexOf(p.fact)}">${esc(p.text)}</button>` : `<mark class="typed" title="Not from the file">${esc(p.kind === "missing" ? "no such figure" : p.text)}</mark>`).join("");
}
function memo(el, m) {
  const all = [m.headline, ...m.because, ...m.against, ...m.missing].flatMap(s => read(s, m.g)), good = all.filter(p => p.kind === "figure").length, bad = all.filter(p => p.kind === "typed" || p.kind === "missing").length;
  const part = (t, a) => a.length ? `<h3>${t}</h3><ul>${a.map(s => `<li>${prose(s, m.g)}</li>`).join("")}</ul>` : "";
  el.innerHTML = `${m.saved ? `<p class="small">A real run by Claude Opus, recorded on 22 December 2026 with this page's own instructions and tools${meta.shared ? "" : ", with the ending hidden"}. ${meta.shared ? "Choose Start over, then Have Claude work this loan, to run Claude live." : "Press the button on the next loan to run Claude live."}</p>` : ""}${m.rate == null ? "" : `<p class="small"><b>Answered at a rate of ${show.rate(m.rate)}.</b>${Math.abs(m.rate - rate) > 1e-9 ? ` The slider now says ${show.rate(rate)}, so this answer is out of date. Ask again.` : ""}</p>`}<div class="callout">${m.call == null ? "" : `<p class="big">${m.call ? "Claude calls it: repaid on time" : "Claude calls it: not on time"}</p>`}<p style="margin:0">${prose(m.headline, m.g)}</p>${m.chance == null ? "" : `<p class="small" style="margin:8px 0 0">Claude's own estimate of repayment on time: ${m.chance}%. It is a judgment, not a filed figure.</p>`}</div>
   ${part("Why", m.because)}${part("The other side", m.against)}${part("What Claude would ask for", m.missing)}
   <p class="small">${good} ${good === 1 ? "figure" : "figures"} filled in by the page. ${bad ? `${bad} ${bad === 1 ? "number" : "numbers"} Claude typed itself, marked red: do not rely on ${bad === 1 ? "it" : "them"}.` : "No typed numbers were detected."} Pick a figure to see where it comes from. A right figure can still be used in a wrong argument, so read the reasoning.${m.recognised ? " Claude said it may recognise this loan, so do not count this call." : ""}</p>
   ${good ? `<details open><summary>Every figure Claude used, with its name</summary><ul class="small">${[...new Set(all.filter(p => p.kind === "figure").map(p => p.fact))].map(x => `<li>${esc(x.label)}: <b>${esc(x.text)}</b></li>`).join("")}</ul></details>` : ""}
   <ul class="trace">${m.steps.map(s => `<li>${esc(s)}</li>`).join("")}</ul>`;
}
addEventListener("click", e => {
  const b = e.target.closest?.(".fig"), pop = $("pop"); if (!b) { pop.hidden = true; return; }
  const x = [...facts.keys()][b.dataset.f], r = b.getBoundingClientRect(); pop.textContent = `${x.label}: ${x.text}. ${x.source}.`; pop.hidden = false;
  pop.style.left = Math.max(8, Math.min(innerWidth - 310, r.left)) + "px"; pop.style.top = Math.min(innerHeight - pop.offsetHeight - 8, r.bottom + 8) + "px";
});

// ---------- the 2027 skyline ----------
let spots = [];
const DRAWN = 240, hash = s => [...s].reduce((n, c) => Math.imul(n ^ c.charCodeAt(0), 16777619) >>> 0, 2166136261);
function city() {
  const c = $("city"), box = $("cityBox"), W = Math.max(box.clientWidth, 1180), H = 380, d = devicePixelRatio || 1; if (!box.clientWidth) return;
  c.width = W * d; c.height = H * d; c.style.width = W + "px"; c.style.height = H + "px";
  const x = c.getContext("2d"); x.scale(d, d); x.clearRect(0, 0, W, H); spots = [];
  const big = [...due].sort((a, b) => (b.owed || 0) - (a.owed || 0)).slice(0, DRAWN), top = big[0].owed, base = H - 40, gap = 18;
  const by = Array.from({ length: 12 }, () => []); big.forEach(l => by[+l.due.slice(5, 7) - 1].push(l));
  const room = by.map(ls => 34 + ls.length * 4), unit = (W - 32 - gap * 11) / room.reduce((a, b) => a + b); let at = 16;
  by.forEach((ls, m) => {
    const w = room[m] * unit, n = ls.length, mix = [...ls].sort((a, b) => hash(a.id) - hash(b.id));
    mix.forEach((l, i) => {
      const k = Math.sqrt((l.owed || 0) / top), bw = 13 + Math.round(k * 7) * 5, h = 20 + k * (base - 44), bx = at + (n > 1 ? i / (n - 1) : .5) * Math.max(0, w - bw);
      spots.push({ l, x: Math.round(bx), y: Math.round(base - h), w: bw, h: Math.round(h) });
    });
    x.fillStyle = "#12302f"; x.font = "600 14px 'Instrument Sans',sans-serif"; x.textAlign = "center"; x.fillText(new Date(2027, m).toLocaleDateString("en-US", { month: "short" }), at + w / 2, H - 14); at += w + gap;
  });
  spots.sort((a, b) => b.h - a.h);
  for (const s of spots) {
    const b = s.l.be, known = b !== null, lit = known && b.rate !== null && b.rate >= rate, sel = s.l === chosen;
    x.fillStyle = known ? (lit ? "#12302f" : "#1b3a39") : "#fbd9c0"; x.fillRect(s.x, s.y, s.w, s.h); x.strokeStyle = known ? "#f3a183" : "#12302f"; x.lineWidth = 1; x.strokeRect(s.x + .5, s.y + .5, s.w - 1, s.h - 1);
    if (known) { x.fillStyle = lit ? "#fff3dc" : "#27403e"; for (let wy = s.y + 6; wy < base - 6; wy += 9) for (let wx = s.x + 4; wx < s.x + s.w - 4; wx += 5) x.fillRect(wx, wy, 3, 5); }
    if (sel) { x.strokeStyle = "#b3200f"; x.lineWidth = 4; x.strokeRect(s.x - 1, s.y - 1, s.w + 2, s.h + 2); }
  }
  x.fillStyle = "#12302f"; x.fillRect(0, base, W, 4);
}
let shown = 10;
function list() {
  const k = $("fKind").value, s = $("fState").value, far = l => l.be?.rate == null ? 9 : Math.abs(l.be.rate - rate);
  const order = { close: (a, b) => far(a) - far(b), size: (a, b) => (b.owed || 0) - (a.owed || 0), due: (a, b) => a.due < b.due ? -1 : a.due > b.due ? 1 : 0 }[$("fSort").value];
  const hit = due.filter(l => (!k || l.kind === k) && (!s || l.state === s)).sort(order);
  $("fCount").textContent = hit.length ? `${show.count(hit.length)} ${hit.length === 1 ? "loan" : "loans"}. "Covered up to" is the highest interest rate at which a new loan still repays the old one, on the income we have.` : "No loans match. Choose another state or property kind.";
  $("fRows").innerHTML = hit.slice(0, shown).map(l => `<tr aria-selected="${l === chosen}"><td><button class="link" data-loan="${l.id}">${esc(l.kind)}, ${esc(place(l))}</button></td><td>${when(l.due)}</td><td>${f(l.owed, "money")}</td><td>${!l.be ? "Not enough filed" : l.be.rate == null ? `No rate: ${l.be.why === "value" ? "value" : "income"} too low` : l.be.rate >= .2 ? "Above 20%" : show.rate(l.be.rate)}</td></tr>`).join("");
  $("fMore").hidden = hit.length <= shown;
}
function drawTotals() { // the shared edition holds no 2027 loan files, only monthly totals at each rate
  const w = meta.wall_table, i = Math.round((rate - .03) / .0005), r = w.at[i], mid = when(meta.wall_income.middle), c = $("city"), W = Math.max($("cityBox").clientWidth, 1180), H = 380, d = devicePixelRatio || 1; if (!$("cityBox").clientWidth) return;
  $("dueTitle").textContent = `On ${mid} income, a ${show.rate(rate)} loan would cover ${show.count(r.covered)} of ${show.count(w.known)} loans due in 2027`;
  $("dueNote").textContent = `The debts are current, but the free copy of the filings stops carrying property income in mid 2024, so the typical income here is from ${mid}. Read this as arithmetic, not a forecast. The other ${show.count(w.known - r.covered)} loans owe ${show.money(r.owed)} and would fall ${show.money(r.short)} short in all.`;
  $("cityNote").textContent = "Each tower is a month in 2027. Taller means more loans come due. Lit windows are the share a new loan at this rate would cover. Single loans are left out of this edition on purpose.";
  $("rateText").textContent = `Interest rate on new loans: ${show.rate(rate)}. New loans in these filings lately: ${show.rate(meta.market)}.`;
  c.width = W * d; c.height = H * d; c.style.width = W + "px"; c.style.height = H + "px"; const x = c.getContext("2d"), top = Math.max(...w.months), base = H - 40, step = (W - 32) / 12; x.scale(d, d);
  w.months.forEach((n, m) => { const h = 40 + n / top * (base - 70), bw = step * .7, bx = 16 + m * step + step * .15, cols = 7, rows = Math.floor((h - 14) / 14), lit = Math.round(rows * cols * r.month[m] / n);
    x.fillStyle = "#12302f"; x.fillRect(bx, base - h, bw, h); for (let k = 0; k < rows * cols; k++) { x.fillStyle = k < lit ? "#fff3dc" : "#27504d"; x.fillRect(bx + 7 + k % cols * (bw - 14) / cols, base - 14 - Math.floor(k / cols) * 14, (bw - 14) / cols - 4, 8); }
    x.fillStyle = "#12302f"; x.font = "600 14px 'Instrument Sans',sans-serif"; x.textAlign = "center"; x.fillText(`${new Date(2027, m).toLocaleDateString("en-US", { month: "short" })}: ${r.month[m]} of ${n}`, bx + bw / 2, H - 14); });
  x.fillRect(0, base, W, 4);
}
function drawDue() {
  if (meta.shared) return drawTotals();
  const known = due.filter(l => l.be), lit = known.filter(l => l.be.rate !== null && l.be.rate >= rate), sum = a => a.reduce((n, l) => n + (l.owed || 0), 0);
  const dark = known.filter(l => !lit.includes(l)), mid = when(meta.wall_income.middle);
  $("dueTitle").textContent = `On ${mid} income, a ${show.rate(rate)} loan would cover ${show.count(lit.length)} of ${show.count(known.length)} loans due in 2027`;
  $("dueNote").textContent = `The debts are current, but the free copy of the filings stops carrying property income in mid 2024, so the typical income here is from ${mid}. Read this as a list of files to refresh, not a forecast. The other ${show.count(dark.length)} loans owe ${show.money(sum(dark))} and would fall ${show.money(dark.reduce((n, l) => n + refinance(l, rate).gap, 0))} short in all. ${show.count(due.length - known.length)} more lack the figures to test.`;
  $("rateText").textContent = `Interest rate on new loans: ${show.rate(rate)}. New loans in these filings lately: ${show.rate(meta.market)}.`; city(); list();
}
function pick(l, jump, quiet) {
  chosen = l; if (!quiet) working?.abort(); const b = l.be, box = $("dueAsk");
  detail($("dueDetail"), l, b ? `<p class="small">${b.rate == null ? `No interest rate fixes this one: the ${b.why === "value" ? "property value" : "income"} is the limit.` : `A new loan covers the debt up to a rate of <b>${show.rate(b.rate)}</b>.`}</p>` : "");
  box.innerHTML = `<div class="two"><div><h2>${esc(l.kind)} loan, ${esc(place(l))}</h2><div class="facts">${cell("due", when(l.due))}${cell("owed", f(l.owed, "money"))}${cell(`yearly income, period to ${when(l.noi_to)}`, f(l.noi, "money"))}${cell("occupied then", f(l.occ, "pct"))}${cell("payment status", l.status || "Not filed")}${cell("in a high-risk flood zone", l.flood ? `${l.flood.high} of ${l.flood.checked}` : "No result yet")}</div>
   <p class="small"><a href="https://www.sec.gov/Archives/edgar/data/${l.cik}/${l.acc}/" rel="noopener">Read the filing</a>, loan ${esc(l.asset)}.</p></div>
   <div><h2>Ask Claude about this loan</h2><textarea id="q" aria-label="Your question">What would have to be true for a new loan to repay this one in full?</textarea><div class="row" style="margin-top:10px"><button class="go" id="send" ${sample ? "" : "disabled"}>Ask Claude</button></div>${sample ? "" : `<p class="small" style="margin-top:8px">${LINK[link]}</p>`}</div></div><div class="out" id="brief" aria-live="polite" style="margin-top:18px"></div>`;
  $("send").onclick = () => $("q").value.trim() && work(l, $("brief"), $("send"), $("q").value.trim().slice(0, 1000)); if (l.brief) memo($("brief"), l.brief);
  city(); list(); if (jump) box.scrollIntoView({ block: "start" });
}

// ---------- how it did ----------
function proof() {
  const t = meta.tests.sealed, a = t.one_trust, all = t.all, dev = meta.tests.development.all, NAMES = { "refinance coverage": "Refinance arithmetic", "debt yield": "Debt yield", "debt coverage today": "Income over payments", "loan to value, low is good": "Debt over value" };
  const power = s => Object.entries(s.power).map(([k, [v, lo, hi]]) => `<div class="power"><span>${NAMES[k] || k}</span><span class="track"><i style="left:${lo * 100}%;width:${(hi - lo) * 100}%"></i><b style="left:${v * 100}%"></b></span><b>${v.toFixed(2)}</b></div>`).join("");
  const c = meta.blind, best = c && Object.keys(c.minus_debt_yield).sort((x, y) => c.rank[y][0] - c.rank[x][0])[0], WHO = { opus: "Claude Opus, blind", sonnet: "Claude Sonnet, blind", haiku: "Claude Haiku, blind", average: "The three averaged" };
  const won = c && c.minus_debt_yield[best][0] > 0;
  $("proofTitle").textContent = !c ? "How the refinance arithmetic did" : won ? "Claude ranked these loans better than a simple ratio" : c.rank[best][0] > c.rank["debt yield"][0] ? "Claude did not clearly beat a simple ratio" : "Claude did not beat a simple ratio";
  $("proofLead").textContent = `The rules were written down before these loans were opened: ${show.count(t.tested)} real loans due from ${when(t.from)} to ${when("2026-08-31")}, each seen as it stood a year earlier. ${show.count(t.tested - (t.endings.paid || 0))} of them were not repaid on time.`;
  $("proof").innerHTML = `<div><h2>How well each measure ranks the loans</h2><p class="small">0.50 is a coin toss and 1.00 is perfect. The dot is the result and the line is the 95% range. All ${all.n} loans with every figure:</p>${power(all)}<p class="small" style="margin-top:18px">Only the ${a.n} loans held by one trust, where the full debt is filed rather than inferred:</p>${power(a)}<p class="small" style="margin-top:18px">The ${dev.n} earlier loans used while building, due before ${when(t.from)}. Here neither did much better than a coin toss, so expect results to swing from one period to another:</p>${power(dev)}</div>
   <div><h2>What happened to the loans</h2><table>${Object.entries(t.endings).sort((x, y) => y[1] - x[1]).map(([k, v]) => `<tr><td>${ENDS[k]}</td><td>${v}</td></tr>`).join("")}</table><h2 style="margin-top:26px">Which loans were left out</h2><table>${Object.entries(t.funnel).map(([k, v]) => `<tr><td>${esc(k.replace(/^- /, "Left out: ").replace(/^due/, "Due"))}</td><td>${show.count(v)}</td></tr>`).join("")}<tr><td><b>Tested</b></td><td><b>${t.tested}</b></td></tr></table></div>`;
  const blind = c ? `<h2>How Claude did, blind</h2><p class="small">Three Claude models saw ${c.cases} of these loans with the ending, place and dates hidden, once each and without tools. Debt yield on the same loans: ${c.rank["debt yield"][0].toFixed(2)}.</p>${power({ power: Object.fromEntries(Object.entries(c.rank).filter(([k]) => WHO[k]).map(([k, v]) => [WHO[k], v])) })}
   <p class="small" style="margin-top:14px">Right calls: Opus ${c.right.opus}, Sonnet ${c.right.sonnet}, Haiku ${c.right.haiku}, the refinance arithmetic ${c.right.arithmetic}. Answering "repaid" every time gets ${c.right["always repaid"]}. Asking three models did not beat asking one: they disagreed on ${c.split} loans, and that caught ${c.split_and_best_wrong} of ${WHO[c.best].split(",")[0].slice(7)}'s ${c.best_wrong} mistakes. So this desk uses one model. Here it also has tools and shows its work, and that setup has only been recorded on the ten loans, which is too few to score. An error in the income or debt of ${c.inputs_since_corrected} of these loans was found and fixed after the models saw them.</p>` : "<h2>Claude has not been scored yet</h2>";
  $("limits").innerHTML = `<div>${blind}<button id="copy">Copy Claude's saved runs</button></div>
   <div><h2>What this does not show</h2><ul><li>The set is small. A result here can move by a tenth either way on another set of loans.</li><li>The sealed loans have been run four times. In the first run debt yield beat the arithmetic. Errors in income, debt and duplicates were then found and fixed, and the two have been level since. Results seen after the first run are weaker evidence.</li><li>More than two thirds of the tested loans were due by June 2025 and none after March 2026, because the free copy of the filings has a gap.</li><li>Loans repaid more than a year early are outside the test, so the share not repaid looks higher here than across all loans.</li><li>An extension counts as not on time, even if it was harmless.</li><li>Flood zones are looked up by street address. Where a filing lists several numbers, only the first was checked.</li><li>Large loans are split across trusts. Their full debt is inferred and can miss junior debt.</li><li>Claude may remember well-known properties from training. Names and places are hidden from it, which lowers that risk but does not remove it.</li><li>Bank-only facts, such as the owner's cash or a bank's own limits, are not public and are not here.</li></ul></div>`;
  $("copy").onclick = async e => { const b = e.target; try { await navigator.clipboard.writeText(JSON.stringify(runs, null, 1)); b.textContent = "Copied"; } catch { b.textContent = "Copy was blocked"; } };
}

// ---------- start ----------
function view(v) { document.querySelectorAll(".view").forEach(s => s.hidden = s.id !== "v-" + v); document.querySelectorAll("[data-view]").forEach(b => b.dataset.view === v ? b.setAttribute("aria-current", "page") : b.removeAttribute("aria-current")); if (v === "due") { if (!chosen && !meta.shared) pick(due.filter(l => l.be?.rate && l.hist.length > 12).sort((a, b) => Math.abs(a.be.rate - rate) - Math.abs(b.be.rate - rate))[0] || due[0], false, true); drawDue(); } scrollTo(0, 0); }
async function start() {
  $("intro").textContent = "Opening the loan files…";
  try { const get = n => fetch(`data/${n}.json`).then(r => { if (!r.ok) throw r; return r.json(); }); meta = await get("meta");
    if (meta.shared) { past = [Example.loan]; meta.ten = [Example.loan.id]; } // the edition to share holds no real loans
    else { [past, ten, due] = await Promise.all([get("past"), get("ten").catch(() => ({})), get("due")]); Object.assign(meta, tallies(past, ten, meta.ten)); }
    ten[Example.loan.id] = Example.run; }
  catch { $("intro").textContent = "The loan files did not load. Reload the page to try again."; return; }
  due.forEach(l => l.be = breakEven(l)); rate = Math.round(meta.market * 2000) / 2000; if (meta.shared) document.querySelectorAll(".file").forEach(e => e.hidden = true); $("rate").value = rate * 100;
  $("yes").onclick = () => call(true); $("no").onclick = () => call(false); $("skip").onclick = next;
  const fill = (id, all, xs) => $(id).innerHTML = [`<option value="">${all}</option>`, ...xs.map(([v, t]) => `<option value="${esc(v)}">${esc(t)}</option>`)].join("");
  fill("fKind", "All kinds", [...new Set(due.map(l => l.kind))].sort().map(k => [k, k])); fill("fState", "All states", [...new Set(due.map(l => l.state))].filter(s => CaseFile.STATES[s]).map(s => [s, CaseFile.STATES[s]]).sort((a, b) => a[1].localeCompare(b[1])));
  for (const id of ["fKind", "fState", "fSort"]) $(id).onchange = () => { shown = 10; list(); };
  $("fMore").onclick = () => { shown += 20; list(); };
  $("fRows").onclick = e => { const b = e.target.closest("[data-loan]"); if (b) pick(due.find(l => l.id === b.dataset.loan), true); };
  $("rate").oninput = e => { rate = +e.target.value / 100; drawDue(); if (chosen) { const b = chosen.brief; detail($("dueDetail"), chosen); if (b) memo($("brief"), b); } };
  document.addEventListener("click", e => { const b = e.target.closest?.("[data-view]"); if (b) { history.replaceState?.(null, "", "#" + b.dataset.view); view(b.dataset.view); } });
  $("city").onclick = e => { const r = $("city").getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top, s = spots.filter(s => x >= s.x && x <= s.x + s.w && y >= s.y).sort((a, b) => a.h - b.h)[0]; if (s) pick(s.l, true); };
  new ResizeObserver(() => { if (!$("v-due").hidden) meta.shared ? drawTotals() : city(); }).observe($("cityBox"));
  next(); proof(); Story.draw(); const h = location.hash.slice(1); if (["call", "due", "proof"].includes(h)) view(h);
  try { sample = window.claude ? await window.claude.use("sample") : null; } catch { sample = null; }
  link = sample ? "ready" : "outside"; if (!cur.open) drawAfter(); if (chosen) pick(chosen, false, true);
}
start();
