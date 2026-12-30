"""Payment Repair Agent. The engine works the broken message with tools; the body keeps its hands off money and names."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import Refused, app, load, project

fix = project(__file__, "payment_repair")
REFS = fix.load_refs(str(Path(__file__).parent / "data"))
EXAMPLES = [json.dumps(m, indent=1) for m in json.loads(load(__file__, "example_messages.json"))]
PATHS = {label: path for path, label in fix.LABELS.items()}


@app(__file__, emoji="🔧", name="Payment Repair Agent", group="Payments and treasury",
     line="Works a rejected cross-border payment field by field and refuses to guess an account or a name",
     engine_does="Chooses which defect to look up next, and when to stop and send the payment back",
     body_does="Runs each lookup, blocks any fill with no trusted source, and routes sensitive fills to a person",
     system="You repair rejected payment messages. Look up one defective field at a time. Never invent a value.",
     inputs={"message": "Payment message (JSON)"},
     samples={"Missing bank code": {"message": EXAMPLES[1]}, "No beneficiary name": {"message": EXAMPLES[2]}})
def run(x, engine, body):
    msg = json.loads(x.message)
    bad = fix.find_defects(msg)
    body.fact("Defects found", {fix.LABELS[p]: k for p, k in bad.items()} or "none")
    if not bad:
        return body.release("Nothing to repair")
    fills, tried = {}, set()

    def look_up(field):
        """Get the trusted value for one defective field."""
        path = PATHS.get(field.strip())
        if path not in bad:
            raise Refused("that field is not defective. Defective: " + ", ".join(fix.LABELS[p] for p in bad))
        tried.add(path)
        got = fix.propose(path, msg, REFS, bad)
        if not got["ok"]:
            raise Refused(got["reason"])
        fills[path] = got
        return "%s = %s (from the %s)" % (field, got["value"], got["source"])

    def finish(decision, note):
        """End the case. decision is REPAIR when every defect has a value, otherwise RETURN. note is one sentence for the sending bank."""
        left = [fix.LABELS[p] for p in bad if p not in tried]
        if left:
            raise Refused("not yet. You have not looked up: " + ", ".join(left))

    done = engine.act("Payment %s is rejected. Defective fields: %s." % (msg[fix.MSG_ID], ", ".join("%s (%s)" % (fix.LABELS[p], k) for p, k in bad.items())),
                      {"look_up": (look_up, {"field": tuple(PATHS) + ("",)}), "finish": (finish, {"decision": ("REPAIR", "RETURN", ""), "note": str})})
    if not body.check("The agent closed the case", done is not None):
        return body.finish("", "", held="A payments operator takes it")
    whole = set(fills) == set(bad)
    body.check("The decision matches what was filled", ("REPAIR" in done["decision"].upper()) == whole, "%d of %d defects have a source" % (len(fills), len(bad)))
    if not whole:
        return body.hold("Returned to the sender", done["note"])
    person = [fix.LABELS[p] for p in fills if fix.POLICY[p] == fix.APPROVAL]
    body.check("No fill needs a second pair of eyes", not person, person)
    body.finish("Repaired and released", {fix.LABELS[p]: g["value"] for p, g in fills.items()}, held="Waiting for a payments reviewer")
