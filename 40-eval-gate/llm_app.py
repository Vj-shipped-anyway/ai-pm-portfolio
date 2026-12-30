"""Eval Failure Explainer. The body decides pass or block; the engine reads the failures and says what they have in common."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, as_file, load, printed, project, rows

gate = project(__file__, "eval_gate")
PROBES = load(__file__, "probes.csv")
TEXT = {p["probe_id"]: p for p in rows(PROBES)}
BAD = load(__file__, "example_results.csv")
GOOD = "probe_id,passes,trials,served_model\n" + "".join("%s,%s,10,vendor-balanced-4-20260214\n" % (r["probe_id"], 10 if r["probe_id"] not in ("P005", "P009") else 9) for r in rows(BAD))


def ask_of(p):
    return p.get("question") or p.get("prompt") or p.get("description") or ""


@app(__file__, emoji="🚦", name="Eval Failure Explainer", group="Evals and releases",
     line="Your release was blocked by its test set: says what broke, in one pattern instead of thirty rows",
     engine_does="Finds what the failed questions share and proposes the one experiment to run next",
     body_does="Makes the pass or block decision by itself and checks every question the engine cites",
     system="You debug language model test runs. Find the pattern behind the failures. Name a cause you can test, and one experiment that would prove you wrong. If the served model changed, say so first.",
     inputs={"results": "Test results (CSV)", "pinned_model": "Model you meant to test"},
     samples={"The vendor swapped the model": {"results": BAD, "pinned_model": "vendor-balanced-4-20260214"},
              "A normal run": {"results": GOOD, "pinned_model": "vendor-balanced-4-20260214"}})
def run(x, engine, body):
    report = printed(gate.main, ["check", as_file(PROBES, "probes.csv"), as_file(x.results, "results.csv"), "--pin", x.pinned_model])
    decision = report.rsplit("decision:", 1)[-1].strip().split()[0]
    body.fact("The gate says " + decision, report)
    if decision in ("PASS", "ALLOW"):
        return body.release("Release can go", report.splitlines()[1], proved="Code counted the results and compared them with the baseline.")
    low = sorted((r for r in rows(x.results) if int(r["passes"]) < 0.8 * int(r["trials"])), key=lambda r: int(r["passes"]))
    listed = "\n".join("%s (%s, %s severity): %s of %s right. %s" % (r["probe_id"], TEXT[r["probe_id"]].get("slice", ""), TEXT[r["probe_id"]].get("severity", ""), r["passes"], r["trials"], ask_of(TEXT[r["probe_id"]])) for r in low)
    a = engine.ask("Gate report:\n%s\n\nQuestions that failed most:\n%s" % (report, listed or "none below 80%"),
                   {"pattern": str, "likely_cause": str, "probes_behind_it": [tuple(r["probe_id"] for r in low) or ("none",)], "next_experiment": str})
    known = {r["probe_id"] for r in low}
    body.check("Every question it cites really failed", a["probes_behind_it"] and set(a["probes_behind_it"]) <= known, ", ".join(sorted(set(a["probes_behind_it"]) - known)))
    body.hold("Release blocked" if decision == "BLOCK" else "A person reviews", ["Pattern: " + a["pattern"], "Likely cause: " + a["likely_cause"], "Next: " + a["next_experiment"]] + body.failed)
