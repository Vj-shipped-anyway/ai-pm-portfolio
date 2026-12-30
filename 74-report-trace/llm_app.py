"""Report Number Explainer. Where does this figure come from? The body traces it to source rows; the engine answers in plain words."""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import about, app, load, rows, strays

SPEC = json.loads(load(__file__, "example_report_spec.json"))
FILED = {r["cell_id"]: int(r["value"]) for r in rows(load(__file__, "example_report_filed.csv"))}
THEN, NOW = (rows(load(__file__, "example_loans_%s.csv" % w)) for w in ("filed", "now"))
ADJ = rows(load(__file__, "example_adjustments.csv"))

WORDS = "no one two three four five six seven eight nine ten eleven twelve".split()


def money(c):
    return ("-" if c < 0 else "") + "${:,.2f}".format(abs(c) / 100)


@app(__file__, emoji="🧵", name="Report Number Explainer", group="Governance and audit",
     line="Someone points at a number in a regulatory report and asks where it came from: answers from the source rows",
     engine_does="Explains in three sentences how the number was built and what does not add up",
     body_does="Sums the loans behind it, adds the logged adjustments and compares with today's data",
     system="You explain figures in a regulatory report to a senior reader. Say what the number is, how many loans make it, and anything that does not add up. Use only the figures given. If an amount is unexplained, say so in the first sentence.",
     inputs={"cell": "Cell (such as card.current or card.d01_59)"},
     samples={"An amount nobody can explain": {"cell": "card.current"}, "A clean number": {"cell": "auto.d01_59"}})
def run(x, engine, body):
    c = next((c for c in SPEC["cells"] if c["id"] == x.cell.strip() and c["kind"] == "leaf"), None)
    if not c:
        return body.hold("Pick a cell built from loans", ", ".join(c["id"] for c in SPEC["cells"] if c["kind"] == "leaf"))
    b = next(b for b in SPEC["buckets"] if b["name"] == c["bucket"])

    def inside(rs):
        return {r["loan_id"]: r for r in rs if r["product"] == c["product"] and r["status"] == "open" and r["booked_date"] <= SPEC["as_of"] and r["days_past_due"]
                and int(r["days_past_due"]) >= b["min"] and (b["max"] is None or int(r["days_past_due"]) <= b["max"])}
    then, now = inside(THEN), inside(NOW)
    total = sum(int(r["balance_cents"]) for r in then.values())
    logged = [a for a in ADJ if a["cell_id"] == c["id"]]
    gap = FILED[c["id"]] - total - sum(int(a["amount_cents"]) for a in logged)
    moved = ["%s was %s, now %s" % (i, money(int(then[i]["balance_cents"])), money(int(now[i]["balance_cents"])) if i in now else "gone") for i in then if i not in now or now[i]["balance_cents"] != then[i]["balance_cents"]]
    facts = ["filed: " + money(FILED[c["id"]]), "loans behind it: %d, adding up to %s" % (len(then), money(total)), "logged adjustments: " + (", ".join("%s for %s" % (money(int(a["amount_cents"])), a["reason"]) for a in logged) or "none"),
             "unexplained: " + money(gap), "changed since filing: " + ("; ".join(moved) or "nothing")]
    body.fact("%s, as of %s" % (c["label"], SPEC["as_of"]), facts)

    def test(a):
        known = "\n".join(facts) + SPEC["as_of"] + c["label"]
        body.check("Every figure is traced", not strays(a["explanation"], known), ", ".join(strays(a["explanation"], known)))
        body.check("The explanation is about this figure", about(a["explanation"], known), a["explanation"])
        mixed = re.search(r"\$\S+ loans", a["explanation"])
        body.check("Dollars are not counted as loans", not mixed, mixed.group(0) if mixed else "")
        body.check("The number of loans is right", re.search(r"\b(%d|%s)\b" % (len(then), WORDS[len(then)] if len(then) < len(WORDS) else len(then)), a["explanation"], re.I), "%d loans" % len(then))
        body.check("It says whether the number adds up", a["adds_up"] == (gap == 0), "it said %s" % a["adds_up"])
    a = engine.until("Product %s, loans %s to %s days past due.\n%s\n\nWrite the explanation as three full sentences, not as a list." % (c["product"], b["min"], b["max"] if b["max"] is not None else "any number of", "\n".join(facts)), {"adds_up": bool, "explanation": str}, test)
    if gap and not body.failed:
        return body.hold("%s has no source. Finance must explain it" % money(gap), a["explanation"])
    body.finish("The number is traced", a["explanation"], held="Trace it by hand")
