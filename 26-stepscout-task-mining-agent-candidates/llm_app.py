"""Automation Scout. The engine breaks a job into steps; the body decides by rule which ones an agent may take."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, cite

RULE = {"look something up": "agent", "copy between systems": "agent", "write or change a record": "agent, person approves",
        "send something outside": "agent, person approves", "weigh evidence and decide": "person, agent prepares",
        "approve or sign off": "person only", "talk to a customer": "person, agent prepares"}

SIGN = ("approv", "sign off", "signs off", "signed off", "sign-off", "signoff", "authoris", "authoriz")


@app(__file__, emoji="🔭", name="Automation Scout", group="Agents and tools",
     line="Reads how someone does their job and shows which steps an agent should take, and which it must not",
     engine_does="Splits the description into steps and names what kind of work each one is",
     body_does="Applies one fixed rule per kind of work, so approvals and judgement stay with a person",
     system="You study how office work is done. Split the description into its steps, in order. Quote the worker's words for each step. Pick the kind of work by what the person does, not by how easy it sounds.",
     inputs={"job": "How the work is done today"},
     samples={"Repairing a returned payment": {"job": "I open the case and look up the original payment in the hub, takes maybe 5 minutes. Then I copy the beneficiary details into a spreadsheet, 4 minutes. I compare the name with the bank's advice and decide whether it is a typo or a different person, that is 10 minutes on a bad day. I email the other bank for confirmation, 5 minutes. My team lead signs off the repair, 2 minutes. Then I re-key it in the hub, 6 minutes."},
              "Opening a small business account": {"job": "I pull the company record from the state register, 3 minutes. I type the owner names into our onboarding system, 6 minutes. I call the owner to go through anything odd, 12 minutes. The branch manager approves the account, 3 minutes."}})
def run(x, engine, body):
    def test(a):
        body.check("The work was split into steps", len(a["steps"]) >= 2, "%d steps" % len(a["steps"]))
        for i, s in enumerate(a["steps"], 1):
            body.check("Step %d is in the description" % i, cite(s["quote"], x.job), s["quote"])
        signed = [s for s in a["steps"] if any(w in s["quote"].lower() for w in SIGN)]
        body.check("Sign-off stays with a person", all(RULE[s["kind"]] == "person only" for s in signed), "; ".join(s["quote"] for s in signed if RULE[s["kind"]] != "person only"))
        judged = [s for s in a["steps"] if re.search(r"\b(decid|judg)", s["quote"], re.I) and not RULE[s["kind"]].startswith("person")]
        body.check("Judgement stays with a person", not judged, "; ".join("this is a judgement, not %s: %s" % (s["kind"], s["quote"]) for s in judged))
    a = engine.until("How the work is done today:\n%s\n\nstep is a name of three or four words, such as Look up the payment. A step where somebody decides or compares to decide is a judgement." % x.job, {"steps": [{"step": str, "quote": str, "kind": tuple(RULE), "minutes": int}]},
                     test)
    total = sum(s["minutes"] for s in a["steps"]) or 1
    by = {}
    for s in a["steps"]:
        by[RULE[s["kind"]]] = by.get(RULE[s["kind"]], 0) + s["minutes"]
    body.check("Every minute was stated by the worker", all(str(s["minutes"]) in x.job for s in a["steps"]))
    body.fact("Minutes by who should do it", ["%s: %d of %d minutes" % (k, v, total) for k, v in sorted(by.items(), key=lambda kv: -kv[1])])
    body.finish("An agent could carry %d of %d minutes" % (sum(v for k, v in by.items() if k.startswith("agent")), total),
                ["%s: %s" % (s["step"], RULE[s["kind"]]) for s in a["steps"]], held="Check the steps with the worker")
