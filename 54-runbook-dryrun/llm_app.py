"""Runbook Writer. The engine drafts the steps; the body adds approvals, then dry-runs the file before anyone follows it."""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, as_file, printed, project

dry = project(__file__, "runbook_dryrun")
STEP = {"title": str, "effect": ("read", "write", "notify"), "risk": ("low", "medium", "high"), "command": str, "undo_command": str}
GONE = re.compile(r"\b(purge|delete|drop|truncate|destroy|wipe|rm)\b", re.I)   # nothing brings these back


def as_yaml(title, steps):
    q, out = json.dumps, ["runbook: draft", "title: " + json.dumps(title), "steps:"]
    for i, s in enumerate(steps, 1):
        out += ["  - id: s%d" % i, "    title: " + q(s["title"]), "    effect: " + s["effect"], "    risk: " + s["risk"], "    run: " + q(s["command"])]
        if s["effect"] == "write" and s["risk"] == "high":
            out += ["    approval:", "      role: incident-commander", "      ttl_minutes: 30"]
        if s["effect"] == "write" and s["undo_command"].strip():
            out.append("    rollback: " + q(s["undo_command"]))
    return "\n".join(out) + "\n"


@app(__file__, emoji="📟", name="Runbook Writer", group="Agents and tools",
     line="Turns \"here is how I fix it\" into a runbook that is safe to follow at 3 a.m.",
     engine_does="Breaks the engineer's note into steps and writes the undo for each change",
     body_does="Adds an approval to every risky change and dry-runs the file for missing checks",
     system="You turn an engineer's note into a runbook. Use only commands the note gives. Begin with a step that reads the current state and end with a step that verifies the fix. For every write, give the command that undoes it. Leave undo_command empty for reads and notifications.",
     inputs={"title": "What the runbook is for", "note": "How you fix it, in your own words"},
     samples={"Roll back a scoring model": {"title": "Roll the scoring model back", "note": "First I run modelctl status --target scorer-v7 to see that errors are really above 5%. Then modelctl rollback --target scorer-v7 --to scorer-v6, this is live customer traffic so careful. To go back again: modelctl rollback --target scorer-v6 --to scorer-v7. I post in the channel with chatctl post --channel ai-incident. Then modelctl status --target scorer-v6 to confirm."},
              "A fix with no way back": {"title": "Clear a stuck payment queue", "note": "Check queuectl depth --queue payments. If it is stuck just run queuectl purge --queue payments, it drops everything in there. Check queuectl depth --queue payments again."}})
def run(x, engine, body):
    a = engine.ask("Runbook: %s\nThe engineer's note:\n%s" % (x.title, x.note), {"steps": [STEP]})
    if not a["steps"]:
        return body.hold("No steps found in this note")
    for s in a["steps"]:   # the rule, not the engine, decides what is dangerous
        if GONE.search(s["command"]):
            s["effect"], s["risk"] = "write", "high"
    text = as_yaml(x.title, a["steps"])
    body.fact("The runbook as a file", text)
    def noted(c, s):   # a message to people may add its own text after the command from the note
        return c in x.note or (s["effect"] == "notify" and len(c.split()) > 3 and " ".join(c.split()[:4]) in x.note)

    invented = [c for s in a["steps"] for c in (s["command"].strip(), s["undo_command"].strip()) if c and not noted(c, s)]
    body.check("Every command comes from the note", not invented, "; ".join(invented))
    reads = {s["command"].strip() for s in a["steps"] if s["effect"] == "read"} | {""}
    bare = [s["title"] for s in a["steps"] if s["effect"] == "write" and (s["undo_command"].strip() in reads | {s["command"].strip()} or GONE.search(s["command"]))]
    body.check("Every change can be undone", not bare, "; ".join(bare))
    report = printed(dry.main, ["check", as_file(text, "runbook.yml")])
    body.check("The dry run finds nothing", not re.search(r"[1-9]\d* errors?\b|\bBLOCK", report), report)
    body.finish("Runbook ready", text, held="Not safe to follow yet")
