"""Control Matcher. The engine finds the control that answers a rule even when the words differ; the body checks it still counts."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, project

cmap = project(__file__, "step_04_with_controlmap")
DATA = cmap.load_all()
RULES = {o["obligation_id"]: o for o in DATA["obligations"]}
LIVE = {c["control_id"]: c for c in DATA["controls"]}


@app(__file__, emoji="🧩", name="Control Matcher", group="Governance and audit",
     line="Finds the control that meets a regulatory duty, even when neither uses the other's words",
     engine_does="Reads every control's description and picks the ones that really do what the duty asks",
     body_does="Throws out retired controls, checks scope and the age of the evidence, and asks a person when the keywords disagree with the match",
     system="You match regulatory duties to a bank's controls. A control matches only if doing it would satisfy the duty. Similar words are not enough. In why, say what the control does and also any part of the duty it leaves out. Pick at most three, best first. An empty list is a good answer when nothing fits.",
     inputs={"duty_id": "Duty (OB-01 to OB-%02d)" % len(RULES)},
     samples={"Check the training data": {"duty_id": "OB-02"}, "Keep a written risk process": {"duty_id": "OB-01"}})
def run(x, engine, body):
    o = RULES.get(x.duty_id.strip().upper())
    if not o:
        return body.hold("Unknown duty", "Pick a number from OB-01 to OB-%02d." % len(RULES))
    body.fact("%s, %s" % (o["framework"], o["theme"]), o["statement"])
    listed = "\n".join("%s %s: %s" % (c["control_id"], c["name"], c["description"]) for c in LIVE.values())
    a = engine.ask("Duty: %s\n\nControls:\n%s" % (o["statement"], listed), {"matches": [{"control_id": tuple(LIVE), "why": str}]})
    proved, notes = [], []
    for m in a["matches"][:3]:
        c, fr = LIVE[m["control_id"]], DATA["fresh"].get(m["control_id"], {"state": "none", "age": None})
        full = o["classes"] <= c["classes"]
        ok = c["active"] and full and fr["state"] == "fresh"
        why = "retired" if not c["active"] else "misses " + ", ".join(sorted(o["classes"] - c["classes"])) if not full else "evidence is %s" % fr["state"] if fr["state"] != "fresh" else "full scope, evidence %s days old" % fr["age"]
        body.check("%s %s counts" % (m["control_id"], c["name"]), ok, why)
        (proved if ok else notes).append("%s %s: %s" % (m["control_id"], c["name"], m["why"]))
    rule = [l["control_id"] for l in cmap.controlmap_links(DATA, cmap.THEME_TERMS)[o["obligation_id"]]]
    body.fact("What keyword matching finds", ", ".join(rule) or "nothing")
    if proved:
        backed = [p for p in proved if p.split()[0] in rule]
        if backed:
            return body.release("Covered, with %d control%s to show the examiner" % (len(backed), "" if len(backed) == 1 else "s"), backed + ["Not confirmed by keywords, ask its owner: " + p for p in proved if p not in backed])
        return body.hold("A match nobody else sees. The control's owner confirms the match", proved)
    body.hold("No control with fresh evidence covers this", notes or "No control does what this duty asks.")
