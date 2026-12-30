"""Credit Memo Writer. The engine writes the memo; the body ties every figure back to the spread."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, load, project, rows

tie = project(__file__, "memo_tieout")
SPREAD = load(__file__, "example_spread.csv")
SHOW = ["revenue", "revenue_growth_pct", "ebitda", "ebitda_margin_pct", "debt_ebitda_x", "dscr_x", "current_ratio_x"]


@app(__file__, emoji="📝", name="Credit Memo Writer", group="Lending",
     line="Writes the financial section of a credit memo and ties every figure back to the spread",
     engine_does="Writes the memo and picks what a credit officer should read first",
     body_does="Computes every ratio, and stops the memo if one figure does not match the spread",
     system="You are a credit analyst at a bank. You write short, plain sentences and use only the figures you are given.",
     inputs={"company": "Borrower", "spread": "Financial spread (CSV: period, period_end, line, value, unit)"},
     samples={"A healthy toolmaker": {"company": "Alder Quay Tooling, machined parts", "spread": SPREAD},
              "Same toolmaker after losing a third of its sales": {
                  "company": "Alder Quay Tooling, machined parts", "spread": SPREAD.replace("revenue,47320", "revenue,31600")}})
def run(x, engine, body):
    spread = tie.build_spread(rows(x.spread))
    now, facts = spread["periods"][-1], {}
    for name in SHOW:
        try:
            kind, value, _ = tie.evaluate(spread, name, now)
            facts[name] = "$%.1f million" % (value / 1000000) if kind == "money" else "%.1f%s" % (value, "%" if kind == "pct" else "x")
        except (tie.Unresolved, ArithmeticError):
            pass
    body.fact("Ratios for %s, computed from the spread" % now, facts)
    if "dscr_x" not in facts:
        return body.hold("No debt payments in this spread", "Without them nobody can say whether the borrower can pay. Add cash flow and debt service.")
    coverage = float(facts["dscr_x"].rstrip("x"))

    def fall(text, figure):  # "fell by 27.9%" means -27.9%
        return "-" if re.search(r"\b(fell|fallen|declined?|dropped|down|shrank|decreased)( by)? $", text[:figure["start"]], re.I) else ""

    def test(memo):
        for s in memo["sentences"]:  # link each figure to its source, so the checker can follow it back
            for f in reversed(tie.parse_figures(s["text"])):
                s["linked"] = s.get("linked", s["text"])
                s["linked"] = s["linked"][:f["start"]] + "[%s](spread:%s/%s)" % (fall(s["text"], f) + f["text"], s["source"], now) + s["linked"][f["end"]:]
        found = tie.check_memo("\n".join(s.get("linked", s["text"]) for s in memo["sentences"]), spread)
        wrong = [r["text"] + ": " + r["why"] for r in found if r["status"] != "tied"]
        body.check("Every figure ties to the spread", found and not wrong, wrong or "%d figures, all tie" % len(found))
        body.check("The memo is long enough to use", len(memo["sentences"]) >= 3, "%d sentences, four are asked for" % len(memo["sentences"]))
        future = re.search(r"\b(project\w*|forecast\w*|expected to|will (grow|be|rise|fall))\b", " ".join(s["text"] for s in memo["sentences"]), re.I)
        body.check("Past results are not called a forecast", not future, future.group(0) if future else "none")
        gloom = re.search(r"(can.?not|can.t|unable to|fails? to) (pay|cover|meet)", " ".join(s["text"] for s in memo["sentences"]), re.I)
        body.check("No sentence contradicts the debt coverage", not gloom or coverage < 1, gloom.group(0) if gloom else "none")
        body.check("The view agrees with debt coverage", coverage >= 1 or memo["view"] == "CONCERN",
                   "cash flow covers debt payments %.1f times and the memo says %s" % (coverage, memo["view"]))

    memo = engine.until("""Borrower: %s. Year: %s.
%s

Write four sentences for a lender, most important first. The year is over, so write in the past tense: revenue grew or revenue fell. Each one is a full sentence that copies one figure exactly as written
and says what it means. Name the source of the figure from the list. dscr_x is cash flow divided by debt payments; below 1.0x
the business cannot pay its debt. Then give your overall view and the one question to ask the borrower first."""
                        % (x.company, now, "\n".join("%s = %s" % f for f in facts.items())),
                        {"sentences": [{"source": tuple(facts), "text": str}], "view": ("CONCERN", "WATCH", "COMFORTABLE"), "ask_first": str}, test)
    body.finish("Draft memo, ready for a credit officer",
                "%s\n\nView: %s\nAsk first: %s" % ("\n".join(s["text"] for s in memo["sentences"]), memo["view"], memo["ask_first"]),
                held="The memo stays in draft")
