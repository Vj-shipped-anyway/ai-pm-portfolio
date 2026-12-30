"""Rollback Plan Writer. The body finds what could go wrong with a model change; the engine turns each limit into an alert."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, printed, project

swap = project(__file__, "swapbrief")
DATA = Path(__file__).parent / "data"
REPORT = printed(swap.main, ["brief", str(DATA / "results.csv"), str(DATA / "prices.csv"), "--baseline", "incumbent", "--candidate", "successor",
                             "--critical", "card_disputes,wire_exceptions,kyc_refresh", "--resamples", "300", "--fail-on", "never"])


@app(__file__, emoji="↩️", name="Rollback Plan Writer", group="Evals and releases",
     line="Writes the alerts that send traffic back to the old model, before the new one goes live",
     engine_does="Turns each limit in the test brief into an alert with an owner and a first action",
     body_does="Checks that no limit is left without an alert and that every threshold is copied exactly",
     system="You write on-call alerts for model launches. One alert per trigger in the brief, in the same order. Copy the threshold multiple exactly. The first action must be something one person can do in five minutes.",
     inputs={"brief": "Test brief with its rollback triggers", "on_call": "Who is on call"},
     samples={"A model that got slower and dearer": {"brief": REPORT, "on_call": "Dana in the day, the payments desk at night"},
              "Two triggers written by hand": {"brief": "decision: GO WITH GUARDRAILS\nrollback triggers (write these down before launch):\n  - accuracy on kyc_refresh <= 0.92x baseline over 7 days: send traffic back to the baseline\n  - cost per correct answer >= 1.25x baseline over 24 hours: send traffic back to the baseline", "on_call": "Sam"}})
def run(x, engine, body):
    limits = [l.strip(" -") for l in x.brief.splitlines() if re.search(r"[<>]= ?\d", l)]
    if not limits:
        return body.hold("No triggers in this brief", "Set the limits first. An alert without a limit is a guess.")
    body.fact("Limits that need an alert", limits)
    multiples = [re.search(r"[<>]= ?([\d.]+)", l).group(1) for l in limits]

    def test(a):
        body.check("One alert per limit", len(a["alerts"]) == len(limits), "%d alerts, %d limits" % (len(a["alerts"]), len(limits)))
        for limit, m, alert in zip(limits, multiples, a["alerts"]):
            body.check("Threshold copied: " + m, float(m) == alert["threshold"], alert["threshold"])
            empty = [k for k in ("metric", "window", "owner", "first_action") if not alert[k].strip()]
            body.check("The alert is complete", not empty, "empty: " + ", ".join(empty) if empty else alert["metric"])
            body.check("It watches what the limit is about", any(w[:5] in limit.lower() for w in re.findall(r"[a-z]{4,}", alert["metric"].lower())), alert["metric"])
            body.check("Someone on call owns it", any(w in x.on_call for w in re.findall(r"[A-Z][a-z]+|payments desk", alert["owner"])) or (alert["owner"].strip() and alert["owner"] in x.on_call), alert["owner"])
    a = engine.until("Brief:\n%s\n\nOn call: %s" % (x.brief, x.on_call),
                     {"alerts": [{"metric": str, "threshold": float, "window": str, "owner": str, "first_action": str}]}, test)
    body.finish("%d alerts ready" % len(a["alerts"]), ["%s at %sx over %s: %s. Owner: %s" % (i["metric"], i["threshold"], i["window"], i["first_action"].rstrip("."), i["owner"]) for i in a["alerts"]],
                held="Do not launch yet")
