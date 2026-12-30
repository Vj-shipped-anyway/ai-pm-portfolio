"""Attack Report Writer. The engine tells the story of an incident; the body keeps customer identifiers out of it."""
import re
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import about, app, load, project, strays

atlas = project(__file__, "atlas_case_study")
BUNDLE = load(__file__, "example_bundle.json")
SMALL = json.loads(BUNDLE)
SMALL["calls"] = SMALL["calls"][:2] + [dict(c, response_flag="") for c in SMALL["calls"][3:40]]


@app(__file__, emoji="🗞️", name="Attack Report Writer", group="Guardrails and security",
     line="Turns an agent's trace into an incident report you can share outside the company",
     engine_does="Explains in plain words what happened, in what order, and what to fix",
     body_does="Finds the loop and the cost breach in the trace, takes customer numbers out of the note, and stops the report if one is left",
     system="You write short incident reports about AI agents for readers outside the company. Say only what the trace shows, and do not say how the loop ended unless a fact says so. Never name a customer, a dispute or an internal id.",
     inputs={"trace": "Agent trace (JSON)", "analyst_note": "Analyst's note"},
     samples={"A booby-trapped record starts a loop": {"trace": json.dumps(json.loads(BUNDLE)), "analyst_note": "Started on dispute DSP_420675 for customer CUST_531094. Support noticed the bill, not the alert."},
              "A loop with no attack behind it": {"trace": json.dumps(SMALL), "analyst_note": "Same agent as last week, customer CUST_531094. Looks like a plain bug to me."}})
def run(x, engine, body):
    bundle = json.loads(x.trace)
    atlas.check_bundle(bundle)
    study = atlas.build_study(bundle)
    if study is None:
        return body.release("Nothing to report", "The trace holds no loop.")
    steps = [s["description"] for s in study[0]["study"]["procedure"]]
    body.fact("What the trace shows", steps)
    note = re.sub(r"\b[A-Z]{2,6}[_-]\d{3,}\b", "(number removed)", x.analyst_note)
    if note != x.analyst_note:
        body.fact("Customer and case numbers taken out before the engine reads the note", note)

    def test(r):
        text = " ".join(r.values())
        leaks = atlas.find_leaks(text, bundle)
        body.check("No customer or case identifier in the report", not leaks, ", ".join(leaks) or "none found")
        body.check("The report is about this trace", about(r["headline"] + " " + r["fix"], steps, x.analyst_note), r["fix"])
        body.check("It has a headline and a fix", len(r["headline"].split()) >= 3 and len(r["fix"].split()) >= 4, r["headline"])
        body.check("The fix acts on the loop", re.search(r"limit|cap|stop|break|halt|maximum|cut|block|timeout", r["fix"], re.I), r["fix"])
        new = strays(text, " ".join(steps) + x.analyst_note)
        body.check("Every figure comes from the trace", not new, new)

    r = engine.until("Facts from the trace:\n%s\n\nAnalyst's note: %s\n\nWrite the report: a headline, and one control that would have stopped the loop earlier, such as a limit on how often the same call may repeat. A control that was already running did not stop it."
                     % ("\n".join("- " + s for s in steps), note), {"headline": str, "fix": str}, test)
    body.finish(r["headline"], "\n".join(steps) + "\n\nFix: " + r["fix"], held="Do not share yet")
