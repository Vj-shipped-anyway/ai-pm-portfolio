// The landscape before the loan: a whole bank that opens one level at a time.
// Each place has parts, and a part with a door leads to another place. Lending ends at this page's real loan; deposits and payments end at made-up cases to try.
const BankMap = (() => {
  const C = { ink: "#12302f", deep: "#0c2322", cream: "#fff3dc", coral: "#f3a183", clay: "#e08a6d", red: "#b3200f", dim: "#254b49" };
  const RISK = { low: "Low: nothing moves and nobody is judged", medium: "Medium: it feeds a decision, so a person checks it", high: "High: it moves money, decides or binds the bank, so people do it" };
  // i: what it is; x: one more line; steps also carry who, needs, ai, risk and here (what this desk does)
  const PLACES = {
    bank: { start: "lending", trail: "Bank", title: "A large bank, simplified", scene: "bank", items: {
      deposits: ["Deposits", { does: "Keeps money for households and companies", earns: "Cheap money to lend. It pays interest on some of it", wrong: "Too many people take their money out at once" }, ["deposits", "What if everyone wants it back on one day?", "Go into deposits"]],
      lending: ["Lending", { does: "Lends money out", earns: "Interest, usually the largest part of what a bank earns", wrong: "Borrowers do not pay it back, and the bank takes the loss" }, ["lending", "What happens when borrowers cannot pay it back?", "Go into lending"]],
      payments: ["Payments", { does: "Moves wages, bills and transfers between accounts", earns: "Fees", wrong: "Money goes to the wrong person and is hard to get back" }, ["payments", "What if the money goes to the wrong person?", "Go into payments"]],
      wealth: ["Wealth and markets", { does: "Looks after investments, and helps large clients raise money and trade", earns: "Mostly fees", wrong: "Bad advice, or prices that move fast" }],
      risk: ["Risk", { does: "Sets limits, and checks the lenders from outside the lending team" }],
      compliance: ["Compliance", { does: "Makes sure the law is followed, from identity checks to fair treatment" }],
      treasury: ["Treasury", { does: "Makes sure there is enough cash each day and, with the finance team, a cushion of the bank's own money to absorb losses" }],
      operations: ["Operations", { does: "Runs the systems and paperwork that everything else depends on" }],
      audit: ["Audit", { does: "Checks everyone, including the risk team, and answers to the board" }] } },
    lending: { up: "bank", trail: "Lending", title: "Where does the money come back from?", scene: "street", items: {
      home: ["Homes", { from: "The family's wages", backup: "The house", wrong: "Someone loses a job" }],
      cards: ["Cards", { from: "Wages", backup: "Usually nothing. Losses are expected and priced in", wrong: "Many people fall behind at once" }],
      small: ["Small firms", { from: "The firm's sales", backup: "Equipment, property or the owner's promise", wrong: "A slow season, or one lost customer" }],
      company: ["Large firms", { from: "The company's cash", backup: "Its assets, or limits it agreed to", wrong: "Earnings fall and the debt stays" }],
      property: ["Rented property", { from: "Rent covers the payments. The rest comes from a new loan or a sale", backup: "The building", wrong: "Most of the debt is often due on one day at the end. An owner can pay on time for years and still be unable to finish" }, ["life", "What if it is all owed on one day?", "Go into property loans"]] } },
    life: { up: "lending", trail: "One loan", title: "What a property loan goes through", scene: "road", items: {
      apply: ["Apply", { who: "The relationship manager", needs: "Who the owner is, what the building earns and why they want the loan", ai: "List the papers that are missing", risk: "low" }],
      check: ["Check", { who: "A credit analyst, with an outside appraiser", needs: "Income, tenants, value, insurance and pollution", ai: "Pull figures out of the papers, with the page each came from", risk: "medium" }],
      decide: ["Decide", { who: "A credit officer or committee, apart from whoever brought the loan", needs: "The case for, the case against, the price and the terms", ai: "None. People decide", risk: "high" }],
      sign: ["Sign", { who: "Lawyers and the operations team, who then send the money", needs: "Signed papers and a legal claim on the building", ai: "None for the payment", risk: "high" }],
      watch: ["Watch", { who: "The relationship manager, and a separate review team", needs: "New income figures, promises kept, a fresh risk rating", ai: "Compare each new filing with the last and flag what changed", risk: "medium" }],
      due: ["Due date", { who: "The relationship manager, a credit analyst and an approver, months ahead", needs: "Whether the owner can sell, pay, or borrow enough to clear the debt", ai: "Argue both sides from the figures", risk: "medium", here: "This desk does part of this step, from public filings." }, ["due", "What has to happen before that day?", "Go to the due date"]],
      trouble: ["Trouble", { who: "A team for problem loans", needs: "What the building would bring in, and what the owner can add", ai: "Lay the options side by side", risk: "medium", more: "A loan can get into trouble at any time after signing, not only at the end." }] } },
    due: { up: "life", trail: "Due date", title: "Six jobs, from papers to signature", scene: "tower", start: "sides", end: ["Would you bet that this one gets repaid?", "Open the loan file"], items: {
      gather: ["Gather the papers", { who: "The relationship manager", needs: "Income statements, the list of tenants, a value that is not too old", ai: "List what is missing or out of date", risk: "low" }],
      enter: ["Put figures in one table", { who: "A credit analyst", needs: "The same line from statements that all look different", ai: "Read out each figure for the analyst to confirm", risk: "medium" }],
      test: ["Test a new loan", { who: "A credit analyst", needs: "Income, today's rate, the value of the building, the debt and the new lender's limits", ai: "None. Code runs the sum the same way each time", risk: "medium", here: "This desk does this, in code." }],
      sides: ["Argue both sides", { who: "A credit analyst, in a written memo", needs: "What could go wrong, and what the file does not say", ai: "Claude drafts both sides. It can ask for the sum again at another rate, and code runs it", risk: "medium", here: "Claude does this here, from public filings. A person decides." }],
      decide: ["Decide", { who: "A credit officer or committee", needs: "The memo, and time to question it", ai: "None. People decide", risk: "high", here: "On this page, that is you." }],
      record: ["Agree and record", { who: "Lawyers and the operations team", needs: "The outcome and the reason: repaid, extended on new terms, or refused", ai: "Only a side check of the papers against what was agreed", risk: "high" }] } },
    // ----- deposits -----
    deposits: { up: "bank", trail: "Deposits", title: "When can the money leave?", scene: "jars", items: {
      checking: ["Checking", { does: "Holds money for everyday spending", leave: "At any moment, by card, check or transfer", safe: "Insured by the government up to $250,000 per person, at each bank, for each kind of ownership", wrong: "Someone else gets into the account" }],
      savings: ["Savings", { does: "Holds money for later, and pays some interest", leave: "Usually whenever the customer asks", safe: "Counted together with that person's checking account at the same bank, if owned the same way", wrong: "Customers move it when another bank pays more" }],
      fixed: ["Fixed term", { does: "Holds money until a set date, for a set rate. Also called a certificate of deposit", leave: "On that date. Taking it early usually costs a penalty", safe: "Counted together with that person's other accounts at the same bank, if owned the same way", wrong: "It ends, and the money goes to whoever pays more" }],
      business: ["Business", { does: "Holds a company's money for wages and bills", leave: "At any moment, and often in large amounts", safe: "A separate legal company has its own $250,000 at each bank. Many hold far more, so they often leave first when worried", wrong: "The bank does not know who is really behind the company" }, ["account", "Who is really behind this company?", "See how one opens"]] } },
    account: { up: "deposits", trail: "One account", title: "Six jobs to open a business account", scene: "tower", start: "apply", end: ["Can a true list still hide an owner?", "Find the owner"], next: "tryOwner", items: {
      apply: ["Take the application", { who: "The owner online, or a banker in a branch", needs: "Company name, address, tax number, and what money will come and go", ai: "Answer questions about the form, and hand over to a banker when unsure", risk: "low" }],
      company: ["Check the company is real", { who: "An onboarding specialist", needs: "Papers showing it was formed, and whether the state lists it as active", ai: "Pull out the key facts and show the line each came from", risk: "medium" }],
      people: ["Find the people behind it", { who: "The onboarding specialist", needs: "Who runs it, and anyone who owns a quarter or more, even through another company. Then proof of who each one is", ai: "Draw the ownership chart from the papers and point out gaps", risk: "medium" }],
      names: ["Screen the names", { who: "Software, then an analyst for each possible match", needs: "Whether the company or its people are on the sanctions list, hold public office or appear in bad news", ai: "Lay the records side by side and draft the case note", risk: "medium" }],
      decide: ["Decide", { who: "A person, or a fixed policy for simple cases", needs: "Whether everyone was truly identified, past account problems, and how risky the customer looks", ai: "None. A wrong answer refuses a good customer or lets in a criminal", risk: "high" }],
      watch: ["Keep watching", { who: "A monitoring team", needs: "Whether the money moving fits what the owner described", ai: "Gather the transactions behind an alert and draft a summary", risk: "medium" }] } },
    tryOwner: { up: "account", trail: "Try it", title: "Who owns more than the list shows?", scene: "tryOwner", hint: "Made-up company. It gave the bank a list of its shareholders. Change how much of the holding company Sam owns.", items: {} },

    // ----- payments -----
    payments: { up: "bank", trail: "Payments", title: "Can you get the money back?", scene: "rails", items: {
      card: ["Card", { does: "Pays a shop or a website, from an account or on credit", speed: "Approved in seconds. The shop is paid later", undo: "Often. If it was not you, the bank must look into it by a deadline. If the goods never came, the card network's rules apply", wrong: "Someone else uses the card, or the goods never come" }, ["dispute", "What happens when the customer says it was not me?", "Go into a dispute"]],
      check: ["Check", { does: "Pays by a signed piece of paper", speed: "The bank may have to release the money before it knows the check is good", undo: "Sometimes. It can be stopped or returned", wrong: "A stolen or altered check looks real until it comes back" }],
      ach: ["Bank transfer", { does: "Pays wages and bills in large batches. Bankers call it ACH", speed: "The same day, or a day or two", undo: "Sometimes. Mistakes and payments nobody approved can be sent back, within limits", wrong: "A wrong or false payment is noticed too late" }],
      wire: ["Wire", { does: "Sends one payment, often a large one", speed: "The same day, often within minutes", undo: "No. The bank can only ask for it back", wrong: "The customer is tricked into paying a criminal" }, ["wire", "What gets checked before it leaves?", "Go into a wire"]],
      instant: ["Instant", { does: "Moves money between accounts at any hour", speed: "Seconds, day and night", undo: "Not if you sent it, even if you were tricked. If someone else did, the bank may owe you a refund", wrong: "There is no time to notice a scam" }] } },
    wire: { up: "payments", trail: "One wire", title: "Seven jobs to send one payment", scene: "tower", start: "take", end: ["Would you let this one go?", "Try a payment"], next: "tryWire", items: {
      take: ["Take the instruction", { who: "The customer online, or staff in a branch or on the phone", needs: "Who is paid, which account, how much and by when", ai: "Point out what is missing before the customer sends it", risk: "low" }],
      customer: ["Make sure it is the customer", { who: "Front-line staff, using steps agreed with the customer", needs: "Proof that the order came from someone allowed to give it. If the supplier's bank details changed, how the customer checked them", ai: "Point out what is unusual. It may add a check but never remove one", risk: "medium" }],
      limits: ["Check limits and money", { who: "The payment system, and someone with authority above the limit", needs: "Who may approve, the limit, and the money in the account", ai: "None. A fixed rule gives the same answer every time", risk: "high" }],
      names: ["Screen the names", { who: "Software, then a compliance analyst for each possible match", needs: "Whether anyone in the payment is on the sanctions list", ai: "Lay the records side by side and draft the case note", risk: "medium" }],
      repair: ["Repair what is broken", { who: "A payments specialist", needs: "The field that failed, and the original order", ai: "Suggest a fix and show where it came from. A person approves it, and the checks run again", risk: "medium" }],
      release: ["Release the money", { who: "A second person, or a fixed limit for smaller payments", needs: "That every earlier check is closed", ai: "None. Once it goes, the bank cannot take it back", risk: "high" }],
      confirm: ["Confirm and balance", { who: "The operations team", needs: "Whether the bank's record matches the payment system's record", ai: "Draft the reply to \"Where is my payment?\"", risk: "low" }] } },
    dispute: { up: "payments", trail: "One dispute", title: "Six jobs when a customer says it was not me", scene: "tower", hint: "For debit cards and electronic payments. Credit cards follow their own rule. Read it from the bottom up.", start: "hear", end: ["When does the bank run out of time?", "Try the clock"], next: "tryClock", items: {
      hear: ["Hear the customer", { who: "A phone agent, a branch or the app", needs: "The day they first reported it, which payment, and whether a card was lost", ai: "Turn the call into a draft case, read back to the customer", risk: "medium" }],
      clocks: ["Start the clocks", { who: "The case system, watched by a disputes specialist", needs: "The day of the first report, the kind of account, and holidays", ai: "None. Counting days is a job for a fixed rule", risk: "medium" }],
      credit: ["Give the money back for now", { who: "The bank, when it needs longer to look", needs: "Whether the first deadline, usually ten business days, will be missed", ai: "None. The rule decides when the credit is due", risk: "high" }],
      look: ["Look into it", { who: "A disputes specialist", needs: "How the payment was approved, from where, and what the shop says", ai: "Put the records on one timeline and point out what nobody has read", risk: "medium" }],
      decide: ["Decide", { who: "A disputes specialist", needs: "Proof. The law puts the burden on the bank", ai: "None. People decide, and a denial gets a second look", risk: "high" }],
      explain: ["Explain it", { who: "The bank, in writing", needs: "The real reason, and the customer's right to see the papers", ai: "Draft the letter, with each reason tied to its evidence", risk: "medium" }] } },
    tryWire: { up: "wire", trail: "Try it", title: "Should this payment go?", scene: "tryWire", hint: "Made-up payment. Switch the facts and watch what the checks can and cannot see.", items: {} },
    tryClock: { up: "dispute", trail: "Try it", title: "When must the bank act?", scene: "tryClock", hint: "Made-up case. Move the day the paperwork arrived.", items: {} },
  };
  let here = "bank", pick = "lending", open = () => {}, route = ["bank"]; // route is the path shown on the trail
  let from = "email", called = "none", late = 7, share = 80; // the made-up cases
  const el = id => document.getElementById(id), still = () => matchMedia("(prefers-reduced-motion:reduce)").matches;
  const at = () => PLACES[here], door = k => at().items[k]?.[2], first = p => PLACES[p].start || Object.keys(PLACES[p].items).find(k => PLACES[p].items[k][2]);
  const spot = (k, cls = "", art = "") => { const it = at().items[k], tower = at().scene === "tower", lead = tower ? k === at().start : door(k), tag = tower ? (it[1].here && k !== "decide" ? "this desk" : "") : lead ? "go in" : "";
    return `<button class="spot ${lead ? "path" : ""} ${cls}" data-spot="${k}" aria-pressed="${k === pick}">${art}<span>${tower ? `${Object.keys(at().items).indexOf(k) + 1}. ` : ""}${it[0]}</span>${tag ? `<em>${tag}</em>` : ""}</button>`; };
  const svg = (box, body, cls = "") => `<svg viewBox="${box}" preserveAspectRatio="${cls === "road" ? "none" : "xMidYMax meet"}" class="${cls}" aria-hidden="true">${body}</svg>`;
  const win = (x, y, w, h, nx, ny, on = C.cream, gap = .45) => { let s = ""; const cw = w / nx, ch = h / ny; for (let r = 0; r < ny; r++) for (let c = 0; c < nx; c++) s += `<path d="M${(x + c * cw + cw * gap / 2).toFixed(1)} ${(y + r * ch + ch * gap / 2).toFixed(1)}h${(cw * (1 - gap)).toFixed(1)}v${(ch * (1 - gap)).toFixed(1)}h${(-cw * (1 - gap)).toFixed(1)}z" fill="${(r * 7 + c * 3) % 5 === 1 ? C.dim : on}"/>`; return s; };

  const ROOM = { // small pictures inside the four rooms
    deposits: `<circle cx="40" cy="40" r="25" fill="none" stroke="currentColor" stroke-width="6"/><circle cx="40" cy="40" r="7" fill="currentColor"/><path d="M40 21v12M40 47v12M21 40h12M47 40h12" stroke="currentColor" stroke-width="5"/>`,
    lending: `<path d="M12 66V34l28-20 28 20v32z" fill="currentColor"/><path d="M33 66V48h14v18z" fill="${C.coral}"/>`,
    payments: `<path d="M10 28h46M44 14l15 14-15 14M70 54H24M36 40L21 54l15 14" fill="none" stroke="currentColor" stroke-width="7"/>`,
    wealth: `<path d="M12 66V46h13v20zM33 66V32h13v34zM54 66V14h13v52z" fill="currentColor"/>`,
  };
  const person = (x, c, s = 1) => `<g transform="translate(${x} ${60 - 46 * s}) scale(${s})"><circle cx="10" cy="7" r="7" fill="${c}"/><path d="M0 46V26a10 10 0 0 1 20 0v20z" fill="${c}"/></g>`;
  const SHOPS = {
    home: `<path d="M14 150V96l46-38 46 38v54z" fill="${C.ink}"/><path d="M4 100l56-47 56 47" fill="none" stroke="${C.red}" stroke-width="9"/><path d="M50 150v-28h20v28z" fill="${C.cream}"/><path d="M28 104h16v14H28zM76 104h16v14H76z" fill="${C.cream}"/>`,
    cards: `<path d="M10 150V84h100v66z" fill="${C.ink}"/><path d="M26 98h68v38H26z" fill="${C.cream}"/><path d="M26 106h68v9H26z" fill="${C.red}"/><path d="M4 84h112l-8-16H12z" fill="${C.clay}"/>`,
    small: `<path d="M12 150V78h96v72z" fill="${C.ink}"/><path d="M4 78h112v14q-9 9-18 0-9 9-19 0-9 9-19 0-9 9-19 0-9 9-18 0-9 9-19 0z" fill="${C.red}"/><path d="M22 106h44v30H22zM78 106h20v44H78z" fill="${C.cream}"/>`,
    company: `<path d="M6 150V88l30 18V88l30 18V88l30 18V46h16v104z" fill="${C.ink}"/>${win(12, 114, 88, 26, 5, 1)}<path d="M96 38q8-14 22-10" fill="none" stroke="${C.clay}" stroke-width="7"/>`,
    property: `<path d="M22 150V14h70v136z" fill="${C.ink}"/><path d="M92 24l14 9v117H92z" fill="${C.deep}"/>${win(26, 20, 62, 108, 4, 8)}<path d="M50 150v-14h14v14z" fill="${C.coral}"/>`,
  };
  const SCENE = {
    bank: () => `<div class="mbank">${svg("0 0 700 60", `<path d="M350 2L700 56V60H0V56z" fill="${C.ink}"/><circle cx="350" cy="36" r="11" fill="${C.coral}"/>`, "roof")}
      <div class="rooms">${["deposits", "lending", "payments", "wealth"].map(k => spot(k, "room", svg("0 0 80 80", ROOM[k]))).join("")}</div>
      <div class="street">${[["Households", person(10, C.ink) + person(38, C.red, .85) + person(62, C.clay, .6)], ["Companies", person(20, C.ink) + person(48, C.dim, .95)], ["Investors", person(20, C.red) + person(48, C.ink, .9)]].map(([n, p]) => `<div>${svg("0 0 90 60", p)}<span>${n}</span></div>`).join("")}</div>
      <p class="under">Shared teams under every room</p><div class="cellar">${["risk", "compliance", "treasury", "operations", "audit"].map(k => spot(k, "team")).join("")}</div></div>`,
    street: () => `<div class="mstreet">${svg("0 0 700 300", `<circle cx="590" cy="60" r="44" fill="${C.cream}" opacity=".85"/><path d="M0 300V190h60v-50h54v80h50v-60h70v90h60V150h50v-40h56v100h60v-50h70v70h50v-90h60v60h60v90z" fill="${C.clay}" opacity=".45"/>`, "far")}${["home", "cards", "small", "company", "property"].map(k => spot(k, "shop", svg("0 0 120 150", SHOPS[k]))).join("")}</div>`,
    road: () => `<div class="mroad">${svg("0 0 700 420", `<path d="M70 96H560q84 0 84 84t-84 84H130" fill="none" stroke="${C.ink}" stroke-width="34" stroke-linecap="round"/><path d="M70 96H560q84 0 84 84t-84 84H130" fill="none" stroke="${C.cream}" stroke-width="3" stroke-dasharray="14 14"/><path d="M336 292v82h20M560 292v82h-72" fill="none" stroke="${C.red}" stroke-width="8" stroke-dasharray="2 14" stroke-linecap="round"/>`, "road")}
      ${[["apply", 11, 23], ["check", 35, 23], ["decide", 60, 23], ["sign", 84, 23], ["watch", 80, 63], ["due", 48, 63], ["trouble", 60, 89]].map(([k, x, y]) => `<div style="left:${x}%;top:${y}%">${spot(k, "stop")}</div>`).join("")}
      <p style="left:15%;top:63%">Repaid, sold or renewed</p></div>`,
    // how freely each kind of deposit can leave: an open jar, a loose lid, a locked one
    jars: () => `<div class="mstreet mjars">${[["checking", 74, 0], ["savings", 58, 1], ["fixed", 46, 2], ["business", 100, 0]].map(([k, h, lid]) => spot(k, "shop", svg("0 0 120 170", `<path d="M22 46h76v98q0 6-6 6H28q-6 0-6-6z" fill="${C.cream}" stroke="${C.ink}" stroke-width="5"/><path d="M27 ${145 - h * .86}h66v${h * .86}H27z" fill="${C.clay}"/><path d="M27 ${145 - h * .86}h66" stroke="${C.red}" stroke-width="5"/>
      ${lid === 0 ? `<path d="M60 38V10M48 20l12-12 12 12" fill="none" stroke="${C.red}" stroke-width="6"/>` : lid === 1 ? `<path d="M16 36l84-14 2 13-84 14z" fill="${C.ink}"/>` : `<path d="M16 32h88v15H16z" fill="${C.ink}"/><path d="M49 88h22v20H49z" fill="${C.ink}"/><path d="M53 88v-7a7 7 0 0 1 14 0v7" fill="none" stroke="${C.ink}" stroke-width="5"/>`}`))).join("")}</div>`,
    // how final each kind of payment is: the further right, the harder it is to get back
    rails: () => `<div class="mrails">${["card", "check", "ach", "wire", "instant"].map((k, i) => `<div style="--far:${[8, 22, 40, 76, 76][i]}%">${spot(k, "rail")}<i aria-hidden="true">${svg("0 0 60 40", i < 3 ? `<path d="M50 20H12M26 6L10 20l16 14" fill="none" stroke="${C.ink}" stroke-width="7"/>` : `<path d="M8 20h38M32 6l16 14-16 14" fill="none" stroke="${C.red}" stroke-width="7"/>`)}</i></div>`).join("")}<p><span>Can be sent back</span><span>Hard to get back</span></p><p class="small">Our view of a typical case. The rules differ for people and companies.</p></div>`,
    tower: () => `<div class="mtower"><i></i>${Object.keys(at().items).reverse().map(k => spot(k, "floor")).join("")}</div>`,
    tryOwner: () => { const o = owner(share), box = (x, y, w, a, b, hot) => `<rect x="${x}" y="${y}" width="${w}" height="46" fill="${hot ? C.red : C.ink}"/><text x="${x + w / 2}" y="${y + 20}" text-anchor="middle" fill="${C.cream}" font-size="14" font-weight="700">${a}</text><text x="${x + w / 2}" y="${y + 37}" text-anchor="middle" fill="${C.cream}" font-size="13">${b}</text>`;
      return `<div class="mtry"><p class="big">The list adds up to 100%</p><div role="img" aria-label="Ownership chart. Dana owns 60%. A holding company owns 24%, and Sam owns ${share}% of it. Sam also owns 6% directly. Two others own 5% each.">${svg("0 0 340 214", `<path d="M55 116v52M165 46v24M165 116v52M233 34h22v134M313 116v52" stroke="${C.ink}" stroke-width="4" fill="none"/>${box(105, 0, 128, "Sam", `${o.total}% in all`, o.hit)}${box(4, 70, 92, "Dana", "60%")}${box(103, 70, 126, "Holding co.", "24%")}${box(276, 70, 62, "2 others", "5% each")}<text x="172" y="63" font-size="13" font-weight="700" fill="${C.ink}">${share}% of it</text><text x="261" y="130" font-size="13" font-weight="700" fill="${C.ink}">6%</text>${box(4, 168, 334, "The company opening the account", "100%")}`)}</div>
      <label class="slide"><span>Sam's share of the holding company <b>${share}%</b></span><input type="range" id="tryShare" min="0" max="100" step="5" value="${share}"></label></div>`; },
    tryWire: () => `<div class="mtry"><p class="big">$48,200 to the usual supplier</p><fieldset><legend>Where did the account number come from?</legend>${radio("from", from, [["file", "Same as the last twelve payments"], ["email", "New, in an email this morning"]])}</fieldset>
      <fieldset ${from === "file" ? "disabled" : ""}><legend>Who has called to check it?</legend>${radio("called", called, [["none", "Nobody"], ["bank", "The bank called the customer"], ["supplier", "The customer called the supplier, on the number they already had"]])}</fieldset></div>`,
    tryClock: () => { const d = clock(late); return `<div class="mtry"><p class="big">$640 the customer did not spend</p><p>The customer called on Monday, November 2, 2026.</p><label class="slide"><span>Paper form arrived <b>${late ? `${late} days later` : "the same day"}</b></span><input type="range" id="tryLate" min="0" max="18" step="1" value="${late}"></label>
      <ol class="days" aria-hidden="true">${["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map(x => `<li class="head">${x}</li>`).join("")}${d.days.map(x => `<li class="${x.n === 2 ? "call" : ""} ${x.off ? "off" : ""} ${x.end ? "end" : ""} ${x.wrong ? "wrong" : ""}">${x.n === 2 ? "call" : x.n > 30 ? `Dec ${x.n - 30}` : x.n}</li>`).join("")}</ol><p class="small">Counting starts the day after the call. Faded days do not count: weekends and the November 11 and 26 holidays. The solid red day is the first deadline. The outlined one is where a clock started from the form would end.</p></div>`; },
  };

  const radio = (name, now, opts) => opts.map(([v, label]) => `<label><input type="radio" name="${name}" value="${v}" ${v === now ? "checked" : ""}>${label}</label>`).join("");
  // ten business days from a date in November 2026, skipping weekends and Veterans Day
  const day = n => new Date(Date.UTC(2026, 10, n)), closed = n => [0, 6].includes(day(n).getUTCDay()) || n === 11 || n === 26, say = n => day(n).toLocaleDateString("en-US", { weekday: "long", day: "numeric", month: "long", timeZone: "UTC" });
  const tenth = n => { for (let k = 0; k < 10;) if (!closed(++n)) k++; return n; };
  function clock(delay) { const end = tenth(2), wrong = tenth(2 + delay); return { end, wrong, days: Array.from({ length: wrong - 1 }, (_, i) => i + 2).map(n => ({ n, off: closed(n), end: n === end, wrong: wrong !== end && n === wrong })) }; }
  const owner = s => { const through = Math.round(24 * s) / 100, total = Math.round((through + 6) * 100) / 100; return { through, total, hit: total >= 25 }; };
  const VERDICT = {
    tryOwner: () => { const o = owner(share); return `<h3>${o.hit ? "Sam has to be named and checked" : "Sam is under the line"}</h3><dl><div><dt>What the list shows</dt><dd>Dana 60%, a holding company 24%, Sam 6%, two others 5% each. Only Dana is over a quarter</dd></div>
      <div><dt>What the holding company's papers add</dt><dd>${share}% of 24% is ${o.through}%. Add Sam's own 6% and it is ${o.total}%</dd></div><div><dt>The line</dt><dd>25% or more, counted through other companies too</dd></div></dl>
      <p>${o.hit ? "Every line on the list was true, but Sam should have been named as an owner. A bank can usually rely on what the customer says, unless something it has seen raises a doubt. These papers do." : "The rule does not ask for Sam as an owner here. A bank can still ask if something looks arranged to stay under the line."} The person who runs the company must be named either way.</p>
      <p class="here">AI could read the papers and draw a chart like this. That is not built here. Code adds up the shares, and a person asks the question.</p>`; },
    tryWire: () => { const risky = from === "email", safe = !risky || called === "supplier", passes = ["The order came from the customer", "The name is the usual supplier's. That does not prove who owns the account", "The money is in the account: $310,000", "It is under the $50,000 limit", "The name is not on the sanctions list", "Every field is filled in"];
      return `<h3>${safe ? (risky ? "This doubt is cleared" : "Nothing here says stop") : "Hold it"}</h3><ul class="ticks">${passes.map(x => `<li>${x}</li>`).join("")}<li class="${safe ? "" : "no"}">${!risky ? "The account is the one always used" : called === "supplier" ? "The supplier confirmed the new account" : "The account is new, and nobody has asked the supplier"}</li></ul>
      <p>${!risky ? "Software and a second person can release it as usual." : called === "none" ? "The usual checks pass, and it may still be going to a criminal. Once it leaves, the bank can only ask for it back." : called === "bank" ? "This proves the customer sent the order. It does not prove the account is the supplier's, because the customer believes the email too." : "Someone who knows the truth has been asked, on a number the email could not change. The other checks still have to hold."}</p>
      <p class="here">AI could point out the changed account. A person makes the call and a person releases the money. Nothing on this page does that for real.</p>`; },
    tryClock: () => { const c = clock(late), gap = c.days.filter(x => x.n > c.end && x.n <= c.wrong && !x.off).length, slow = 2 + late > c.end;
      return `<h3>${say(c.end)}</h3><dl><div><dt>The first deadline</dt><dd>Usually ten business days after the call. By then the bank decides, or credits the money and keeps looking.</dd></div><div><dt>The outer limit</dt><dd>With that credit, usually 45 days in all, and 90 in some cases.</dd></div><div><dt>What a clock started from the form would show</dt><dd>${gap ? `${say(c.wrong)}. The bank would be ${gap} business day${gap > 1 ? "s" : ""} late and think it was on time` : "The same day, because the form came at once"}</dd></div></dl>
      ${slow ? "<p>If the bank asked on the call for written confirmation and it came after ten business days, the credit may not be due. The bank still has to finish looking into it.</p>" : ""}<p class="here">Code should count this, not AI. The answer is fixed, and a model adds only a chance of being wrong.</p>`; },
  };
  function panel() {
    if (VERDICT[at().scene]) { el("mapSay").innerHTML = VERDICT[at().scene](); return; }
    const [name, t] = at().items[pick];
    const NAMES = { does: "What it does", earns: "What the bank gets", from: "Paid back from", backup: "The backup", speed: "How fast", undo: "Can it be undone?", leave: "When it can leave", safe: "What is protected", wrong: "How it goes wrong", who: "Who", needs: "Needs to know", ai: t.here || /^None/.test(t.ai) ? "Where AI fits" : "Where AI could fit (an idea, not built here)", risk: "Risk if AI did it, our view" };
    el("mapSay").innerHTML = `<h3>${name}</h3><dl>${Object.keys(NAMES).filter(k => t[k]).map(k => `<div><dt>${NAMES[k]}</dt><dd>${k === "risk" ? RISK[t.risk] : t[k]}</dd></div>`).join("")}</dl>${t.more ? `<p>${t.more}</p>` : ""}${t.here ? `<p class="here">${t.here}</p>` : ""}`;
    document.querySelectorAll("[data-spot]").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.spot === pick)));
    next();
  }
  const OTHER = { tryOwner: ["Next, how money moves", "Go into payments", "payments"], tryWire: ["Seen the other case?", "Go into a dispute", "dispute"], tryClock: ["Seen the other case?", "Go into a wire", "wire"] };
  const SHORT = { tryOwner: () => { const o = owner(share); return `Sam owns ${o.total}% in all. ${o.hit ? "The list shows only 6%." : "Under the 25% line."}`; }, tryWire: () => from === "email" && called !== "supplier" ? "Hold it. Nobody has asked the supplier." : from === "email" ? "This doubt is cleared. The supplier confirmed." : "Nothing here says stop.", tryClock: () => { const c = clock(late); return `First deadline: ${say(c.end)}.${c.wrong > c.end ? ` The form's clock says ${say(c.wrong)}.` : ""}`; } };
  function next() { // the trail, the question and the button follow the part that is picked
    const o = OTHER[here], d = o || door(pick) || (at().end ? [null, ...at().end] : door(first(here)));
    if (here === "bank") route = ["bank"];
    el("mapTrail").innerHTML = route.map(k => `<li><button data-place="${k}" ${k === here ? 'aria-current="step"' : ""}>${PLACES[k].trail}</button></li>`).join("");
    el("mapAsk").innerHTML = o ? `<span class="wide">${o[0]}</span><span class="tight">${SHORT[here]()}</span>` : d[1]; el("mapGo").textContent = o ? o[1] : d[2]; el("mapUp").hidden = here === "bank";
  }
  function scene() {
    const p = at(), tower = p.scene === "tower"; if (!route.includes(here)) { route = [here]; while (PLACES[route[0]].up) route.unshift(PLACES[route[0]].up); }
    el("mapTitle").textContent = p.title; el("mapScene").innerHTML = SCENE[p.scene](); el("mapHint").textContent = p.hint || (tower ? here === "due" ? "Read it from the bottom up. It opens on job four, where Claude works." : "Read it from the bottom up. Pick any floor to see more." : "Pick any part to see more. Parts marked “go in” open up."); panel(); if (VERDICT[p.scene]) next();
  }
  function to(n, how) { // go in through the coral spot, or back out of it
    const box = el("mapScene"), inward = depth(n) > depth(here), near = box.querySelector(`[data-spot="${pick}"]`);
    const swap = () => { const back = Object.keys(PLACES[n].items).find(k => PLACES[n].items[k][2]?.[0] === here); here = n; pick = back || first(n); scene(); if (how) { el("mapTitle").focus({ preventScroll: true }); if (el("mapTrail").getBoundingClientRect().top < 0) el("mapTrail").scrollIntoView(); } };
    if (still() || !box.animate) return swap();
    if (near) { const a = box.getBoundingClientRect(), b = near.getBoundingClientRect(); box.style.transformOrigin = `${(b.left + b.width / 2 - a.left) / a.width * 100}% ${(b.top + b.height / 2 - a.top) / a.height * 100}%`; }
    box.animate([{ transform: "none", opacity: 1 }, { transform: `scale(${inward ? 2.4 : .7})`, opacity: 0 }], { duration: 260, easing: "ease-in" }).onfinish = () => { swap(); box.style.transformOrigin = "50% 50%"; box.animate([{ transform: `scale(${inward ? .8 : 1.3})`, opacity: 0 }, { transform: "none", opacity: 1 }], { duration: 300, easing: "ease-out" }); };
  }
  const depth = k => PLACES[k].up ? depth(PLACES[k].up) + 1 : 0;
  function go() { if (OTHER[here]) return to(OTHER[here][2], true); const d = door(pick) || (!at().end && door(first(here))); if (d) to(d[0], true); else if (here === "due") open(); else to(at().next, true); }
  function draw(onOpen) {
    open = onOpen;
    el("map").innerHTML = `<ol id="mapTrail" aria-label="Where you are"></ol><div class="mapgrid"><div class="mapleft"><h2 id="mapTitle" tabindex="-1"></h2><p class="small" id="mapHint"></p><div id="mapScene"></div></div>
      <div id="mapSay" aria-live="polite"></div><div class="mapnext"><p id="mapAsk"></p><div class="row"><button class="go" id="mapGo"></button><button id="mapUp">Back out</button></div></div></div>`;
    scene();
    el("map").onclick = e => { const s = e.target.closest("[data-spot]"), t = e.target.closest("[data-place]");
      if (s && s.dataset.spot === pick && door(pick) && e.detail) go(); else if (s) { pick = s.dataset.spot; panel(); if (el("mapSay").getBoundingClientRect().top > innerHeight - 160) el("mapSay").scrollIntoView({ block: "center", behavior: still() ? "auto" : "smooth" }); } else if (t && t.dataset.place !== here) to(t.dataset.place, true); else if (e.target.id === "mapUp") to(at().up, true); else if (e.target.id === "mapGo") go(); };
    el("map").oninput = e => { const n = e.target.name; if (n === "from") from = e.target.value; else if (n === "called") called = e.target.value; else if (e.target.id === "tryLate") late = +e.target.value; else if (e.target.id === "tryShare") share = +e.target.value; else return;
      const key = e.target.id ? "#" + e.target.id : `[name=${n}][value=${e.target.value}]`; el("mapScene").innerHTML = SCENE[at().scene](); panel(); next(); el("map").querySelector(key).focus({ preventScroll: true }); };
  }
  return { draw, PLACES };
})();
