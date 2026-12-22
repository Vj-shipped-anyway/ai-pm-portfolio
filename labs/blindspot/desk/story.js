// The opening story: one made-up loan, worked the way a bank does it and then with Claude. Real loans appear only as counts.
const Story = (() => {
  const ID = Example.loan.id;
  const SRC = {
    refi: ["OCC Bulletin 2024-29, refinance risk", "https://occ.gov/news-issuances/bulletins/2024/bulletin-2024-29.html"],
    cre: ["FDIC examination module, commercial real estate lending", "https://fdic.gov/risk-management-manual-examination-policies/commercial-real-estate-lending"],
    policy: ["2023 interagency statement on commercial real estate workouts", "https://www.govinfo.gov/content/pkg/FR-2023-07-06/html/2023-14247.htm"],
    review: ["Interagency guidance on credit risk review systems", "https://www.federalreserve.gov/frrs/guidance/interagency-guidance-on-credit-risk-review-systems.htm"],
    lend: ["OCC handbook, lending and loan portfolio risk management", "https://occ.gov/publications-and-resources/publications/comptrollers-handbook/files/lending-loan-portfolio-risk-management/pub-ch-lending-loan-portfolio.pdf"],
    appraisal: ["Interagency Appraisal and Evaluation Guidelines", "https://www.federalreserve.gov/frrs/guidance/interagency-appraisal-and-evaluation-guidelines.htm"],
    earn: ["Chicago Fed, How do banks make money?, 2004", "https://www.chicagofed.org/-/media/publications/economic-perspectives/2004/ep-4qtr2004-part3-deyoung-rice-pdf.pdf"],
    wires: ["FDIC examination module, wire transfers", "https://www.fdic.gov/risk-management-manual-examination-policies/sc-wires.pdf"],
    ic3: ["FBI, wire fraud leaflet", "https://www.ic3.gov/Outreach/Brochures/IC3-FFKC_Domestic.pdf"],
    fednow: ["FedNow operating procedures", "https://www.frbservices.org/wp-content/uploads/101326-fednow-service-operating-procedures.pdf"],
    fedwire: ["Federal Reserve, Fedwire assessment", "https://www.federalreserve.gov/paymentsystems/fedfunds_coreprinciples.htm"],
    ach: ["Nacha, reversals", "https://www.nacha.org/rules/reversals-and-enforcement"],
    achback: ["Nacha, unauthorized returns", "https://www.nacha.org/rules/limitation-warranty-claims"],
    rege: ["Regulation E, error resolution", "https://www.law.cornell.edu/cfr/text/12/1005.11"],
    efta: ["Electronic Fund Transfer Act, burden of proof", "https://www.law.cornell.edu/uscode/text/15/1693g"],
    insured: ["FDIC, deposit insurance", "https://www.fdic.gov/resources/deposit-insurance/understanding-deposit-insurance"],
    liquid: ["FDIC examination manual, liquidity", "https://www.fdic.gov/system/files/2024-06/section6-1.pdf"],
    cip: ["Customer identification rule", "https://www.ecfr.gov/current/title-31/subtitle-B/chapter-X/part-1020/subpart-B/section-1020.220"],
    owners: ["FFIEC manual, beneficial owners", "https://bsaaml.ffiec.gov/manual/AssessingComplianceWithBSARegulatoryRequirements/03"],
    gao: ["GAO, AI use and oversight in financial services, 2025", "https://www.gao.gov/products/gao-25-107197"],
  };
  const link = k => `<a href="${SRC[k][1]}" rel="noopener">${SRC[k][0]}</a>`;
  let l, choice = null, cut = 0, rate, gone = false;

  // what a reviewer reads, paper by paper: every value comes from example.js
  const papers = () => [
    ["The loan record", "from the monthly servicing report", [
      ["Debt still owed", f(l.owed, "money"), "The amount a new loan has to replace."],
      ["Interest rate", f(l.loan_rate, "rate"), "A low old rate hides how hard it will be to borrow again."],
      ["Full debt due", when(l.due), "Until then the owner only keeps up the payments. On that day everything is owed."],
      ["Payment status", l.status, "The owner can carry the old loan. It says little about getting a new one."]]],
    ["Operating statements", "from the owner", [
      ["Yearly income after running costs", f(l.noi, "money"), "The money that pays the lender."],
      ["In the report before this one", f(before(), "money"), "A jump between two reports. Someone has to ask why."],
      ["When the loan was made", f(l.noi0, "money"), "Income has slipped since then."],
      ["Income over loan payments", f(l.dscr, "times"), "Looks strong, but the payments cover interest only."]]],
    ["Rent roll", "from the owner", [
      ["Space occupied", f(l.occ, "pct"), "Empty space earns nothing and costs money to fill."],
      ["Largest tenant's share", f(l.tenant, "pct"), "One departure can take a large part of the income."],
      ["That tenant's lease ends", when(l.tenant_to), "A new lender asks who will still be paying rent after the due date."]]],
    ["Appraisal and maps", "from an appraiser the lender picks, and public maps", [
      ["Property value", f(l.value, "money"), "What a sale might bring back to the lender."],
      ["Date of that value", when(l.value_on), "An old value describes an old market."],
      ["Debt as a share of it", f(l.owed / l.value, "pct"), "Only as good as the date above."],
      ["High-risk flood zone", l.flood ? (l.flood.high ? "Yes" : "No") : "No result", "Flood insurance may be required before a loan is renewed."]]],
  ];
  const HIDDEN = [["The owner's cash and other debts", "who could fill a gap"], ["Every other tenant, rent and lease", "whether the rest can carry the loan"], ["Inspection and environmental reports", "repairs or pollution that swallow the income"], ["Local rents and empty space", "whether a lost tenant could be replaced"], ["Any right to extend", "it can turn a deadline into a choice"]];
  const before = () => { const xs = l.hist.map(h => h[1]).filter(v => v != null); return xs.findLast(v => Math.abs(v / xs.at(-1) - 1) > .01) ?? null; };

  const cover = () => refinance(l, rate, { noi: cut, value: 0 });
  function test() {
    const t = cover(), max = Math.max(l.owed, refinance(l, l.loan_rate).byIncome || 0) * 1.05, w = v => Math.min(100, v / max * 100);
    $("stSay").innerHTML = `<b class="big">${t.coverage >= 1 ? "A new loan covers it" : `${show.money(t.gap)} short`}</b><span>At ${show.rate(rate)}${cut ? `, with income down ${show.pct(-cut)}` : ", with income unchanged"}, this formula gives a new loan of ${show.money(Math.min(t.byIncome, t.byValue))} against a debt of ${show.money(l.owed)}.</span>`;
    $("stBar").innerHTML = `<i class="${t.coverage >= 1 ? "" : "low"}" style="width:${w(Math.min(t.byIncome, t.byValue))}%"></i><b style="left:${w(l.owed)}%"><span>debt</span></b>`;
    $("stRateOut").textContent = show.rate(rate); $("stCutOut").textContent = cut ? show.change(cut) : "no change";
    document.querySelectorAll("[data-try]").forEach(b => b.setAttribute("aria-pressed", String(Math.abs(rate - TRY[b.dataset.try][0]()) < 1e-6 && Math.abs(cut - TRY[b.dataset.try][1]()) < 1e-6)));
  }
  const TRY = { old: [() => l.loan_rate, () => 0], now: [() => l.market, () => 0], dip: [() => l.market, () => before() / l.noi - 1], tenant: [() => l.market, () => -l.tenant] };

  function tower() { // the building again, with the largest tenant's share picked out
    const t = refinance(l, l.market, { noi: gone ? -l.tenant : 0, value: 0 });
    $("stTower").innerHTML = building(l, gone ? "dark" : "lit");
    $("stTowerSay").innerHTML = gone ? `<b>Without that share of the income, a new loan falls ${show.money(t.gap)} short.</b> This assumes income falls as much as the space. The file does not give the tenant's rent.` : `<b>The coral windows are one tenant.</b> ${show.pct(l.tenant)} of the space, with a lease that ends ${months(l.due, l.tenant_to)} months after the debt is due.`;
  }

  function ending() {
    const box = $("stEnd"); if (choice === null) return;
    const said = recorded(l), o = meta.offices;
    box.innerHTML = `<p class="big">${choice === said.call ? "You and Claude agree" : "You and Claude disagree"}</p><p>You said ${choice ? "repaid on time" : "not on time"}. Claude put the chance of repayment at ${said.chance}%.</p>
      <p>This loan is made up, so it has no ending and nobody is right. Real office loans do have endings. Of the ${o.n} we hold with every figure filed, <b>${o.bad} were not repaid on time</b>. That count includes extensions, which can be harmless.</p>`;
  }

  const dots = () => { const { n, ok } = meta.game; return { n, ok, html: Array.from({ length: n }, (_, i) => `<i class="${i < ok ? "" : "no"}">${i < ok ? "right" : "wrong"}</i>`).join("") }; };

  function draw() {
    l = { ...Example.loan, open: false, record: null }; rate = l.market;
    const said = recorded(l), t = refinance(l, l.market), c = meta.blind, d = dots(), g = said.g, w = c.cases, line = s => `<li>${prose(s, g)}</li>`;
    const tally = [["Claude Opus", c.right.opus], ["The refinance sum", c.right.arithmetic], ['Saying "repaid" every time', c.right["always repaid"]]];
    $("story").innerHTML = `
<div class="band sky"><div class="in"><div class="open"><h1>Walk into a bank and see how it works</h1><p>Start with the whole bank and go in, one level at a time. Each path ends at a made-up case you can try. The office loan at the end of lending is followed by a test on real ones.</p><button id="stGo">Skip to the loan</button></div>
  <div id="map"></div></div></div>

<div class="band pad" id="stBank"><div class="in"><div class="stage"><div class="hero" aria-hidden="true">${building(l)}</div><div class="ask">
  <h2 id="stFile" tabindex="-1">Can this loan be paid off when it falls due?</h2>
  <p><b>A made-up office building, seen in ${when(l.at)}.</b></p>
  <p>In ${when(l.due)} the owner must hand back ${f(l.owed, "money")} in one go. The building earns ${f(l.noi, "money")} a year. Few owners have that kind of cash, so they borrow again to clear the old loan.</p>
  <p>The lender wants to know two things. Will we be repaid? If not, what do we lose?</p>
  <p class="small">We wrote this loan to behave like the real ones we studied. A real loan can be traced to its building from the figures alone, even rounded, so we do not tell one here. The real loans come at the end, as counts.</p></div></div>
  <h2 style="margin-top:30px">What gets reviewed, and why</h2>
  <div class="papers">${papers().map(([n, from, rows], i) => `<details class="paper" ${i === 0 || innerWidth > 760 ? "open" : ""}><summary><h3>${n}</h3><span class="small">${from}</span></summary>${rows.map(([k, v, why]) => `<div class="fact"><span>${esc(k)}</span><b>${esc(v)}</b><p>${esc(why)}</p></div>`).join("")}</details>`).join("")}</div>
  <div class="hidden"><h3>A bank would also ask for these. They are not in this file, so neither you nor Claude can see them here.</h3><ul>${HIDDEN.map(([k, why]) => `<li><b>${k}</b><span>${why}</span></li>`).join("")}</ul></div></div></div>

<div class="band dark pad"><div class="in two"><div>
  <h2>Paid up is not the same as safe</h2>
  <p>The loan is ${esc(l.status)} and income is ${f(l.dscr, "times")} the payments. A quick look says fine.</p>
  <p>But the old loan costs ${f(l.loan_rate, "rate")} and a new one costs about ${f(l.market, "rate")}. At that rate the same building supports a much smaller loan. It covers the debt with only ${show.pct(t.byIncome / l.owed - 1)} to spare.</p>
  <p>And that rests on the latest income figure. Use the one reported just before it and the answer flips. Try it.</p>
  <div class="tries"><button data-try="old">At the old rate</button><button data-try="now">At today's rate</button><button data-try="dip">On the earlier income</button><button data-try="tenant">Without the big tenant</button></div></div>
 <div><div id="stSay" aria-live="polite"></div><div class="gauge" id="stBar" aria-hidden="true"></div>
  <label class="slide"><span>Rate on the new loan <b id="stRateOut"></b></span><input type="range" id="stRate" min="3" max="10" step="0.01"></label>
  <label class="slide"><span>Change in income <b id="stCutOut"></b></span><input type="range" id="stCut" min="-50" max="0" step="0.1"></label>
  <p class="small">New loan sized so that income is 1.25 times the payments, repaid over 30 years, and at most 75% of value. These are generous settings for an office with empty space and an old appraisal. A careful lender would offer less. "Without the big tenant" takes away the same share of income as of space, which is an assumption.</p></div></div></div>

<div class="band pad"><div class="in"><h2>Now give Claude the same figures</h2>
  <p>It got ${register(l, true).items.length} figures from the file. It was told the loan is made up. It got no names, place or calendar dates, only how many months were left. This is its recorded answer, word for word, with the figures filled in by the page.</p>
  <div class="claude"><div class="memo"><p class="big">${said.call ? "Repaid on time" : "Not on time"}</p><p>${prose(said.headline, g)}</p><h3>Why</h3><ul>${said.because.map(line).join("")}</ul><h3>The other side</h3><ul>${said.against.map(line).join("")}</ul><h3>What it would ask for</h3><ul>${said.missing.map(line).join("")}</ul><p class="small">Pick any underlined figure to see where it came from.</p></div>
   <div><div id="stTower" class="tower"></div><p id="stTowerSay" aria-live="polite" style="margin-top:12px"></p><button id="stGone" aria-pressed="false">Turn off that tenant's lights</button></div></div>
  <p style="margin-top:22px">A good analyst checks lease dates against the due date as routine, so this is not a discovery only a machine could make. What Claude adds is a first draft that argues both sides, with every figure traceable.</p></div></div>

<div class="band dark pad"><div class="in"><h2>What was going on behind that answer</h2>
  <dl class="terms">
   <div><dt>Context</dt><dd>What the AI is given to read. Here, the loan's figures, each with its own label. Nothing else, so what is missing from the file is missing from the answer.</dd></div>
   <div><dt>Tools</dt><dd>What the AI may ask for. On this loan it asked for: ${said.steps.slice(1).map(s => esc(s[0].toLowerCase() + s.slice(1))).join("; ")}. It cannot send, approve or change anything.</dd></div>
   <div><dt>Harness</dt><dd>The ordinary software around the AI. This page hands over the figures, runs the sums Claude asks for, and stops it if it takes too long. Claude never does the arithmetic.</dd></div>
   <div><dt>Guardrails</dt><dd>Limits set in code that the AI cannot change. Claude points at a figure and the page prints it. A number it types itself turns red. This catches invented numbers, not a right number used in a wrong argument.</dd></div></dl></div></div>

<div class="band sky pad"><div class="in two"><div><h2>Your call</h2>
  <p>You have the papers, the sum and Claude's two sides. In a bank this is where the credit officer decides, and Claude gets no vote.</p>
  <div class="row"><button class="go" data-say="yes">Repaid on time</button><button class="go" data-say="no">Not on time</button></div></div>
  <div><div id="stEnd" aria-live="polite"><h3>Human in the loop</h3><p>A person who can say no, placed where it matters. It only works if they see the weak points and have time to think. Someone who clicks yes all day is not a safeguard.</p><p>The ending shows here once you decide.</p></div></div></div></div>

<div class="band pad"><div class="in"><h2>How often is it right?</h2>
  <p>One made-up story proves nothing, so we tested on real loans. Scoring an AI on cases where the answer is already known is called an <b>eval</b>, and this is ours.</p>
  <div class="two" style="margin-top:18px"><div><h3>${w} real past loans, ending hidden</h3>${tally.map(([n, v]) => `<div class="bar"><span>${n}<b>${v} of ${w}</b></span><i style="width:${v / w * 100}%"></i></div>`).join("")}
   <p class="small">Claude was ahead by a few loans, which could be luck. In this test it worked without tools, so it is not a score for the exact set-up shown above. Averaging three Claude models did not beat the best one.</p></div>
   <div><h3>Ten real loans with the set-up shown above</h3><div class="dots" role="img" aria-label="${d.ok} of ${d.n} calls were right">${d.html}</div><p class="small">${d.ok} of ${d.n} right, picked by a rule set in advance. Too few to score. ${d.n - d.ok} were called wrong.${meta.shared ? "" : " You can meet all ten on the desk."} A model may also have read about a loan before, which we cannot fully rule out.</p>
   <div class="row"><button class="go" data-view="call">Work a loan yourself</button><button data-view="proof">See the full results</button></div></div></div></div></div>

<div class="band pad"><div class="in"><details><summary><b>Where the banking facts come from</b></summary><ul class="small"><li>What a bank earns from lending, deposits, payments and wealth work: ${link("earn")}.</li><li>What is insured, and which deposits leave first: ${link("insured")}, ${link("liquid")}. Who must be identified when an account opens: ${link("cip")}, ${link("owners")}.</li><li>Wires are final, and how they are checked: ${link("fedwire")}, ${link("wires")}, ${link("ic3")}. Instant payments settle finally: ${link("fednow")}. When a batch transfer can be sent back: ${link("ach")}, ${link("achback")}.</li><li>Dispute deadlines, and who has to prove what: ${link("rege")}, ${link("efta")}.</li><li>What is watched after a property loan is made, and how problem loans are handled: ${link("cre")}.</li><li>Testing whether a loan can be replaced, near its due date and at today's rates: ${link("refi")}.</li><li>What reviewers read: ${link("cre")}, ${link("policy")}.</li><li>The lender picks the appraiser: ${link("appraisal")}.</li><li>A decision maker apart from the lender: ${link("lend")}.</li><li>Independent review, how often, and not relying on lending staff alone: ${link("review")}.</li><li>One large bank told GAO it avoids generative AI for credit underwriting: ${link("gao")}. That is a fair reason to keep a tool like this away from the decision.</li></ul><p class="small">The map is a simplified large bank. Who does what, where AI could help, the risk levels and why each line matters are general banking practice in our own words. Banks differ.</p></details></div></div>`;
    $("stRate").value = rate * 100; test(); tower(); ending();
    const file = () => { $("stBank").scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion:reduce)").matches ? "auto" : "smooth" }); $("stFile").focus({ preventScroll: true }); };
    $("stGo").onclick = file; BankMap.draw(file);
    $("stRate").oninput = e => { rate = +e.target.value / 100; test(); }; $("stCut").oninput = e => { cut = +e.target.value / 100; test(); };
    document.querySelectorAll("[data-try]").forEach(b => b.onclick = () => { rate = TRY[b.dataset.try][0](); cut = TRY[b.dataset.try][1](); $("stRate").value = rate * 100; $("stCut").value = cut * 100; test(); });
    $("stGone").onclick = e => { gone = !gone; e.target.setAttribute("aria-pressed", gone); e.target.textContent = gone ? "Turn them back on" : "Turn off that tenant's lights"; tower(); };
    document.querySelectorAll("[data-say]").forEach(b => b.onclick = () => { choice = b.dataset.say === "yes"; document.querySelectorAll("[data-say]").forEach(x => x.setAttribute("aria-pressed", x === b)); ending(); });
  }
  return { draw, ID };
})();
