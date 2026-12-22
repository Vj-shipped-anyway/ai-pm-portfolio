// The loan in the story. It is made up. A real loan can be traced from its figures even after rounding, so none is told here.
// Claude's answer to it is a recorded run: see eval/play.cjs.
(function (root) {
  const loan = {
    id: "P000", fiction: true, shared: true, kind: "Office", sites: 1, state: null, split: false, status: "paid up", special: false, modified: false,
    flood: { checked: 1, of: 1, high: 0 }, built: "1990s", sqft: 410000, units: null,
    due: "2024-09-15", at: "2023-08-15", loan_rate: 0.036, market: 0.067, owed: 60e6, value: 104e6, value0: 104e6, value_on: "2019-07-15",
    noi: 5.9e6, noi0: 6.3e6, noi_to: "2023-03-15", dscr: 2.75, dscr0: 2.92, occ: 0.83, occ0: 0.91, tenant: 0.33, tenant_to: "2025-11-15",
    // endings known in August 2023 among the real past loans: all kinds, not repaid on time, offices, offices not repaid on time
    seen: [92, 18, 22, 4], repaid: null, end: null,
    hist: [["2019-12-15", 6.3e6, 0.91], ["2020-06-15", 6.2e6, 0.91], ["2020-12-15", 5.9e6, 0.88], ["2021-06-15", 5.5e6, 0.86], ["2021-12-15", 5.1e6, 0.81],
      ["2022-06-15", 5.2e6, 0.81], ["2022-12-15", 5.4e6, 0.82], ["2023-05-15", 5.9e6, 0.83]].map(h => [...h, null, null, 0]),
  };
  const run = {
    "calls": [
      [
        "retest_new_loan",
        {
          "income_change_percent": -10
        }
      ],
      [
        "retest_new_loan",
        {
          "rate_percent": 7.25
        }
      ],
      [
        "retest_new_loan",
        {
          "value_change_percent": -30
        }
      ],
      [
        "earlier_loans_like_this",
        {}
      ]
    ],
    "answer": {
      "call": "not_on_time",
      "chance_repaid": 42,
      "headline": "A new loan only just covers the debt today, and a largest tenant lease ending {f16} months after the due date makes that thin cushion hard to trust.",
      "because": [
        "On the file's figures a new loan would cover {f25} of the debt, so there is almost no room for bad news.",
        "With an income change of {f34}, the new loan covers only {f36} of the debt and leaves a gap of {f37}.",
        "The largest tenant holds {f15} of the space, and its lease ends {f16} months after the due date, so a new lender may hold back money or lend less.",
        "Income has already fallen {f10} since the loan was made, occupancy has slipped from {f14} to {f13}, and the property value is {f6} months old."
      ],
      "against": [
        "The loan is paid up, and income is {f11} the debt payments at the current low rate.",
        "Debt is only {f27} of the listed value, so the owner has good reason to put in cash to close a small gap.",
        "Of {f48} earlier loans with known endings, only {f49} were not repaid on time, though the office group is small, with {f51} of {f50} missing."
      ],
      "missing": [
        "Whether the largest tenant has renewed or plans to leave.",
        "A fresh property value, since the listed value is {f6} months old.",
        "Whether the owner has a new loan lined up, or cash ready to cover a gap."
      ],
      "recognised": false
    }
  };
  const api = { loan, run };
  if (typeof module !== "undefined") module.exports = api;
  root.Example = api;
})(typeof window === "undefined" ? globalThis : window);
