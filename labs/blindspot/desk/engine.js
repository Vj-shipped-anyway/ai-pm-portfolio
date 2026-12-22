// The refinance arithmetic and the figure register. No AI in this file.
// The same test as ../loans/refinance.py; test/desk.test.js checks the two agree on every loan.
(function (root) {
  const SET = { dscr: 1.25, ltv: 0.75, years: 30 };
  const DAY = 864e5;

  const constant = (rate, years = SET.years) => {
    const m = rate / 12;
    return m ? 12 * m / (1 - (1 + m) ** (-12 * years)) : 1 / years;
  };

  // change: {noi, value} as fractions, e.g. {noi: -0.1}
  function refinance(loan, rate, change = {}) {
    const owed = loan.owed, noi = loan.noi == null ? null : loan.noi * (1 + (change.noi || 0));
    const value = loan.value == null ? null : loan.value * (1 + (change.value || 0));
    const byIncome = noi == null || !rate ? null : noi > 0 ? noi / SET.dscr / constant(rate) : 0;
    const byValue = value == null ? null : value * SET.ltv;
    const best = byIncome == null || byValue == null ? null : Math.min(byIncome, byValue);
    return {
      owed, noi, value, rate, byIncome, byValue, newLoan: best,
      coverage: best == null || !owed ? null : best / owed,
      gap: best == null || !owed ? null : Math.max(0, owed - best),
      limit: best == null ? null : byIncome < byValue ? "income" : "value",
      ltv: owed && value ? owed / value : null, debtYield: owed && noi != null ? noi / owed : null,
    };
  }

  // The highest interest rate at which a new loan still covers the old one.
  function breakEven(loan) {
    if (!loan.owed || loan.noi == null || loan.value == null) return null;
    if (loan.value * SET.ltv < loan.owed) return { rate: null, why: "value" };
    if (loan.noi <= 0) return { rate: null, why: "income" };
    const target = loan.noi / SET.dscr / loan.owed;
    if (target <= constant(0)) return { rate: null, why: "income" };
    let lo = 0, hi = 1;
    if (constant(hi) < target) return { rate: hi, why: null };
    for (let i = 0; i < 50; i++) {
      const mid = (lo + hi) / 2;
      constant(mid) < target ? (lo = mid) : (hi = mid);
    }
    return { rate: lo, why: null };
  }

  // Real loans as counts only: how the recorded calls did, and how the office loans ended
  function tallies(past, runs, ids) {
    const calls = ids.map(id => (runs[id].answer.call === "repaid") === past.find(p => p.id === id).repaid), offices = past.filter(p => p.kind === "Office");
    return { game: { n: calls.length, ok: calls.filter(Boolean).length }, offices: { n: offices.length, bad: offices.filter(p => !p.repaid).length } };
  }

  const trim = (x, d) => x.toFixed(d).replace(/\.0+$/, "");
  const show = {
    money: v => { const a = Math.abs(v), s = v < 0 ? "-$" : "$"; return a >= 1e9 ? s + (a / 1e9).toFixed(2) + "B" : a >= 1e6 ? s + trim(a / 1e6, 1) + "M" : a >= 1e3 ? s + Math.round(a / 1e3) + "K" : s + Math.round(a); },
    pct: v => trim(v * 100, 1) + "%", rate: v => (v * 100).toFixed(2) + "%", times: v => v.toFixed(2) + "x",
    count: v => Math.round(v).toLocaleString("en-US"), text: v => String(v), change: v => (v > 0 ? "+" : "") + trim(v * 100, 1) + "%",
  };

  // Every figure Claude may use gets an id here. Claude writes {f3}; the page writes the number.
  class Register {
    constructor() { this.items = []; }
    add(label, value, unit, source) {
      if (value == null || Number.isNaN(value)) return null;
      const same = this.items.find(f => f.label === label && f.value === value && f.source === source);
      if (same) return same.id;
      const f = { id: "f" + (this.items.length + 1), label, value, unit, text: show[unit](value), source };
      this.items.push(f);
      return f.id;
    }
    get(id) { return this.items.find(f => f.id === id); }
    list(from = 0) { return this.items.slice(from).map(f => `{${f.id}} ${f.label}: ${f.text}`).join("\n"); }
  }

  const WORDS = /\b(?:two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|million|billion|half|halves|halved|doubled|tripled|twice|dozens?|zero|thirds|(?:a|one)[ -](?:third(?! party| parties)|quarter))\b/gi;

  // Split Claude's text into plain words, figures filled in by the page, and anything numeric it typed itself.
  function read(text, reg) {
    const out = [];
    text = String(text).normalize("NFKC");  // full-width digits and fraction signs become ordinary ones
    let last = 0;
    const plain = s => {
      let p = 0;
      const bad = new RegExp(`[-+$]?\\d[\\d,.]*\\d?\\s?(?:%|x\\b|[KMB]\\b)?|${WORDS.source}`, "gi");
      for (const m of s.matchAll(bad)) {
        if (m.index > p) out.push({ kind: "text", text: s.slice(p, m.index) });
        out.push({ kind: "typed", text: m[0] });
        p = m.index + m[0].length;
      }
      if (p < s.length) out.push({ kind: "text", text: s.slice(p) });
    };
    for (const m of String(text).matchAll(/\{\s*(f\d+)\s*\}/g)) {
      plain(text.slice(last, m.index));
      const f = reg.get(m[1]);
      out.push(f ? { kind: "figure", text: f.text, fact: f } : { kind: "missing", text: m[1] });
      last = m.index + m[0].length;
    }
    plain(String(text).slice(last));
    return out;
  }

  const api = { SET, DAY, constant, refinance, breakEven, tallies, show, Register, read };
  if (typeof module !== "undefined") module.exports = api;
  root.Desk = api;
})(typeof window === "undefined" ? globalThis : window);
