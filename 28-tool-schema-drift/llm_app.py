"""Tool Call Migrator. The engine rewrites calls for the new version of a tool; the body validates each one, twice."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, load, project, rows

drift = project(__file__, "tool_schema_drift")
OLD, NEW = (json.loads(load(__file__, "example_%s.json" % v)) for v in ("old", "new"))
CALLS = [json.loads(r["args_json"]) for r in rows(load(__file__, "example_calls.csv"))]
BROKEN = [c for c in CALLS if drift.strict_validate(NEW, c)][:3]


@app(__file__, emoji="🧬", name="Tool Call Migrator", group="Agents and tools",
     line="A tool changed under your agent: rewrites the old calls, or says which ones have no honest translation",
     engine_does="Maps each old call to the new schema and says when the meaning would change",
     body_does="Validates every call before and after, and holds any call where a value had to change",
     system="You migrate tool calls to a new schema. Keep the caller's meaning. If the new schema has no value that means the same thing, pick the closest and say in what_changed what is lost.",
     inputs={"call": "An old call (JSON arguments)", "schema": "The new tool schema (JSON)"},
     samples={"An option that was removed": {"call": json.dumps(BROKEN[0] if BROKEN else CALLS[0]), "schema": json.dumps(NEW)},
              "A renamed argument": {"call": json.dumps({"account_id": "ACC-963646", "limit": 130}), "schema": json.dumps(
                  {"name": "get_transaction_history", "description": "List recent transactions.", "parameters": {"type": "object", "required": ["account_id"], "properties": {
                      "account_id": {"type": "string", "description": "Account identifier."},
                      "page_size": {"type": "integer", "minimum": 1, "maximum": 200, "description": "How many transactions to return."}}}})}})
def run(x, engine, body):
    old, new = json.loads(x.call), json.loads(x.schema)
    before = drift.strict_validate(new, old)
    if not before:
        return body.release("Nothing to migrate", "The old call is still valid.")
    body.fact("Why the old call now fails", before)

    def test(a):
        try:
            args = json.loads(a["new_arguments_json"])
            if not isinstance(args, dict):
                raise ValueError
        except ValueError:
            return body.check("The new call is JSON", False, a["new_arguments_json"])
        body.check("The new call is valid", not drift.strict_validate(new, args), "; ".join(drift.strict_validate(new, args)))
    a = engine.until("Old call: %s\n\nWhat broke: %s\n\nNew schema:\n%s" % (x.call, "; ".join(before), x.schema),
                     {"new_arguments_json": str, "what_changed": str}, test)
    if body.failed:
        return body.hold("Ask the tool's owner")
    was, now = (sorted(json.dumps(v) for v in args.values()) for args in (old, json.loads(a["new_arguments_json"])))
    same = json.loads(a["new_arguments_json"])
    moved = [k for k in old if k in same and same[k] != old[k]]
    body.check("Arguments that kept their name kept their value", not moved, moved)
    body.check("Every value was carried over unchanged", was == now, "before %s, now %s" % (", ".join(was), ", ".join(now)))
    body.finish("Send this instead", a["new_arguments_json"], held="A value had to change, so the call may mean something else. Ask the tool's owner")
