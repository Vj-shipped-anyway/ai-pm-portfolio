"""Tool Permission Linter. The engine reads what each tool does; the body cuts the permissions down to that."""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, load, project

lint = project(__file__, "mcp_scope_lint")


@app(__file__, emoji="🧹", name="Tool Permission Linter", group="Guardrails and security",
     line="Reads a tool server's manifest and finds permissions no tool needs",
     engine_does="Decides from its name and description whether an unlabelled tool reads, writes or deletes",
     body_does="Checks every tool against its permissions and proposes a smaller set. It can only ever remove",
     system="You classify tools by the most powerful thing they do. Looking something up is read. Creating or changing a record is write. Removing a record is delete. If unsure, pick the more powerful one.",
     inputs={"manifest": "Tool server manifest (JSON)"},
     samples={"A server that asks for too much": {"manifest": json.dumps(json.loads(load(__file__, "example_manifest.json")))},
              "A tidy server": {"manifest": json.dumps(json.loads(load(__file__, "example_clean.json")))}})
def run(x, engine, body):
    raw = json.loads(x.manifest)
    first = lint.lint(lint.parse_manifest(raw))
    body.fact("%d tools, %d permissions reachable" % (first["tools"], first["reach"]), "No label says what these do: " + (", ".join(first["unjudged"]) or "none"))
    unknown = [t for t in raw["tools"] if t["name"] in first["unjudged"]]
    if unknown:
        a = engine.ask("Tools:\n%s" % "\n".join("%s: %s" % (t["name"], t.get("description", "")) for t in unknown),
                       {"tools": [{"name": tuple(t["name"] for t in unknown), "effect": ("read", "write", "delete"), "why": str}]})
        effect = {t["name"]: t["effect"] for t in a["tools"]}
        body.check("Every unlabelled tool was judged", set(effect) == {t["name"] for t in unknown}, ", ".join("%s: %s" % kv for kv in effect.items()))
        for t in unknown:
            if effect.get(t["name"]) == "read" and re.search(r"\b(creat|updat|chang|writ|send|sent|delet|remov|cancel|clos|approv|post|add)", t["name"].replace("_", " ") + " " + t.get("description", ""), re.I):
                body.check("%s only reads" % t["name"], False, "its description says it changes something")
            if effect.get(t["name"]) in ("read", "write"):
                t["annotations"] = dict(t.get("annotations", {}), readOnlyHint=effect[t["name"]] == "read", destructiveHint=False)
    if body.failed:
        return body.hold("A person labels these tools first")
    m = lint.parse_manifest(raw)
    report, plan = lint.lint(m), lint.propose(m)
    for f in report["findings"]:
        body.finding("%s %s" % (f["tool"], f["scope"]) if f["tool"] else f["scope"], f["message"])
    text = ["%s %s%s" % (g["action"], g["scope"], " to " + ", ".join(g["to"]) if g["action"] == "narrow" else "") for g in plan["grants"]]
    body.fact("Smaller set: %d permissions reachable, down from %d" % (plan["reach_after"], plan["reach_before"]), text)
    if report["findings"]:
        return body.hold("%d problems. Apply the smaller set first" % len(report["findings"]), text)
    body.release("Clean", "Every permission is used by a tool.")
