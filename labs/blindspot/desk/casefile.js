// What Claude is given: the loan's figures, the gaps in them, the published rules and the instructions. No page code here.
(function (root) {
const { SET, constant, refinance, breakEven, show, Register } = typeof require === "function" && typeof module !== "undefined" ? require("./engine.js") : root.Desk;
const when = d => d ? new Date(d + "T00:00").toLocaleDateString("en-US", { month: "short", year: "numeric" }) : "not filed";
const months = (a, b) => Math.round((new Date(b) - new Date(a)) / 864e5 / 30.44);

const source = l => l.fiction ? "The made-up loan file" : l.id[0] === "P" && !l.open && !l.shared ? "SEC filing, link shown after the ending" : l.acc ? `SEC filing ${l.acc}, loan ${l.asset}` : "SEC filing, rounded in this shared edition";
const STATES = Object.fromEntries("AL Alabama,AK Alaska,AZ Arizona,AR Arkansas,CA California,CO Colorado,CT Connecticut,DE Delaware,DC Washington DC,FL Florida,GA Georgia,HI Hawaii,ID Idaho,IL Illinois,IN Indiana,IA Iowa,KS Kansas,KY Kentucky,LA Louisiana,ME Maine,MD Maryland,MA Massachusetts,MI Michigan,MN Minnesota,MS Mississippi,MO Missouri,MT Montana,NE Nebraska,NV Nevada,NH New Hampshire,NJ New Jersey,NM New Mexico,NY New York,NC North Carolina,ND North Dakota,OH Ohio,OK Oklahoma,OR Oregon,PA Pennsylvania,PR Puerto Rico,RI Rhode Island,SC South Carolina,SD South Dakota,TN Tennessee,TX Texas,UT Utah,VT Vermont,VA Virginia,WA Washington,WV West Virginia,WI Wisconsin,WY Wyoming".split(",").map(s => [s.slice(0, 2), s.slice(3)]));
const place = l => l.fiction ? "made up" : l.shared ? "place withheld" : l.sites > 1 ? `${l.sites} properties, ${STATES[l.state] || "several states"}` : STATES[l.state] || "place not filed";

function register(l, blind, rate = l.market) {
  const g = new Register(), t = refinance(l, rate), b = breakEven(l), src = source(l);
  const add = (n, v, u, s = src) => g.add(n, v, u, s), calc = `Worked out by this page from ${l.fiction ? "the" : "filed"} figures`;
  add("Debt still owed" + (l.split ? " on the whole loan, inferred from its payments because it is split across trusts" : ""), l.owed, "money", l.split ? calc : src);
  add("Interest rate on this loan", l.loan_rate, "rate");
  add("Rate on new loans used here", rate, "rate", rate === l.market && l.fiction ? "Set for this example, close to rates in real filings at the time" : rate === l.market ? "Median of loans made in the nine months before, same filings" : "Set on this page");
  add("Months from this file to the due date", months(l.at, l.due), "count", calc);
  add("Property value used", l.value, "money"); add("Age of that value in months", l.value_on ? Math.max(0, months(l.value_on, l.at)) : null, "count", calc);
  add("Yearly income from the property, before debt", l.noi, "money", l.noi_to ? `${src}, scaled to twelve months, period to ${l.fiction ? "the latest report" : blind ? "latest filed" : when(l.noi_to)}` : src);
  add("Age of that income, the occupancy and the coverage figure, in months", l.noi_to ? Math.max(0, months(l.noi_to, l.at)) : null, "count", calc);
  const ch = l.noi && l.noi0 ? l.noi / l.noi0 - 1 : null;
  add("Income when the loan was made", l.noi0, "money"); add(ch < 0 ? "Fall in income since the loan was made" : "Rise in income since the loan was made", ch == null ? null : Math.abs(ch), "pct", calc);
  add("Income divided by debt payments, latest", l.dscr, "times"); add("Income divided by debt payments, when made", l.dscr0, "times");
  add("Share of the building occupied, latest", l.occ, "pct"); add("Share occupied when made", l.occ0, "pct");
  add("Largest tenant's share of the space", l.tenant, "pct");
  if (l.tenant && l.tenant_to) add("Months from the due date to the largest tenant's lease end (negative means before)", months(l.due, l.tenant_to), "count", calc);
  add("Year built", l.built, "text"); add("Payment status", l.status, "text");
  add("With a special servicer, the team for troubled loans", l.special ? "yes" : "no", "text"); add("Terms already changed once", l.modified ? "yes" : "no", "text");
  if (l.flood) { add("Properties checked against FEMA maps", l.flood.checked, "count", "FEMA flood map service, by address"); add("Properties in a high-risk flood zone", l.flood.high, "count", "FEMA flood map service, by address"); }
  add("Most a new loan would lend on income", t.byIncome, "money", calc); add("Most a new loan would lend on value", t.byValue, "money", calc);
  add("New loan as a share of the debt", t.coverage, "pct", calc); add("Shortfall a new loan would leave", t.gap, "money", calc);
  add("Debt as a share of value", t.ltv, "pct", calc); add("Income as a share of debt (debt yield)", t.debtYield, "pct", calc);
  if (t.limit) add("Which limit is tighter", t.limit === "income" ? "income" : "property value", "text", calc);
  if (l.owed) { add("Yearly income needed for a new loan to cover the debt at this rate", l.owed * constant(rate) * SET.dscr, "money", calc); add("Property value needed for a new loan to cover the debt", l.owed / SET.ltv, "money", calc); }
  if (b?.rate) add("Highest rate at which a new loan still covers the debt", b.rate, "rate", calc);
  return g;
}

function unseen(l) { // what this file cannot tell anyone, worked out by the page rather than by Claude
  const a = l.value_on ? months(l.value_on, l.at) : null, out = [];
  if (a > 18) out.push(`The property value is ${a} months old.`);
  if (l.split) out.push("The full debt is inferred, and any junior debt behind it is not in the filings.");
  if (l.noi_to && months(l.noi_to, l.at) > 9) out.push(`The latest income covers a period that ended ${months(l.noi_to, l.at)} months before this file.`);
  if (!l.flood) out.push("There is no flood map result for this address yet.");
  out.push("The owner's cash, other loans and wish to keep the property are not public.", "Whether the owner had a right to extend is not in the file.");
  return out;
}

const RULES = {
  loan_to_value: "Interagency Guidelines for Real Estate Lending (12 CFR 34, subpart D, appendix A): banks set their own limits, which should not exceed 85% of value for improved property. Loans renewed or restructured without new money are among those that may fall outside the limits. Exceptions are recorded and reported to the board.",
  flood: "Flood rules (12 CFR 22): when a bank makes, increases, extends or renews a loan on a building in a special flood hazard area where flood insurance is available, the building must be insured for the term. The filings do not show whether insurance is in place.",
  workouts: "2023 interagency policy statement on commercial real estate loan accommodations and workouts: working prudently with a creditworthy borrower is encouraged, and a restructured loan is not marked down only because the property is worth less than the debt.",
  debt_coverage: "No federal rule sets a minimum debt coverage ratio. The 1.25 used on this page is a common bank setting.",
};

const STYLE = `Rules for figures: never write a number, in digits or in words, not even in sayings. Point at a figure by its id in braces, like {f3}, and the page prints the value. Use only ids you were given. Do not do arithmetic yourself; use the tool. Do not name or guess the property, owner or place. If you think you recognise the loan, set "recognised" to true and still answer only from the file.
Write for a busy credit officer: short plain sentences, no dashes, no jargon without a gloss.`;

function prompt(l, g, question) {
  const head = `You are working a ${l.fiction ? "made-up commercial property loan file, written to resemble real ones" : "real commercial property loan file"}. Property: ${l.kind}. ${l.sites > 1 ? "Several properties." : "One property."}\nFigures:\n${g.list()}\n\n${STYLE} Each figure prints with its unit, so check the id points at the figure you mean.\n\n`;
  if (question) return head + `What this file cannot tell anyone:\n${unseen(l).join("\n")}\nIf the income is old, say so first and treat the test as a starting point, not a finding.\n\nQuestion from the person: ${question}\nUse the tools where they help. Reply with only JSON: {"headline": one sentence, "because": [up to 4 sentences], "against": [the strongest points the other way, up to 3], "missing": [what you would ask for next, up to 3], "recognised": false}. Speak about what would have to be true, not about whether this borrower will fail.`;
  return head + `Call it: about a year after this file, ${l.fiction ? "would you expect the full debt to be" : "was the full debt"} repaid on time? "Not on time" includes extensions, late payment and losses. Test at least one change in the conditions before deciding. Earlier loans may help if any endings are known yet. Reply with only JSON: {"call": "repaid" or "not_on_time", "chance_repaid": 0 to 100, "headline": one sentence, "because": [up to 4 sentences], "against": [the strongest points the other way, up to 3], "missing": [what would most change your mind, up to 3], "recognised": false}. The chance_repaid field is the only place a number is allowed.`;
}

const api = { STATES, when, months, source, place, register, unseen, RULES, prompt };
if (typeof module !== "undefined") module.exports = api;
root.CaseFile = api;
})(typeof window === "undefined" ? globalThis : window);
