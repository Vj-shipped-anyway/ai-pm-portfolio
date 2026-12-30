"""Tool Description Writer. The engine documents a tool; the body proves the text matches the schema by calling it."""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, project

watch = project(__file__, "step_04_with_schemawatch")
PAY = {"name": "schedule_payment", "parameters": {"type": "object", "required": ["account_id", "payee_id", "amount"], "properties": {
    "account_id": {"type": "string"}, "payee_id": {"type": "string"},
    "amount": {"type": "number", "minimum": 1, "maximum": 25000}, "run_in_days": {"type": "integer", "minimum": 0, "maximum": 90}}}}
CARD = {"name": "block_card", "parameters": {"type": "object", "required": ["card_id", "reason"], "properties": {
    "card_id": {"type": "string"}, "reason": {"type": "string", "enum": ["lost", "stolen", "fraud_suspected"]}, "notify_customer": {"type": "boolean"}}}}


@app(__file__, emoji="🪧", name="Tool Description Writer", group="Agents and tools",
     line="Writes the description an agent reads before it calls your tool, and tests it with a real call",
     engine_does="Describes when to use the tool and every argument, then writes one example call",
     body_does="Checks that no argument or limit is missing and that the example call is valid",
     system="You document tools for AI agents. Say when to use the tool and when not to. For each parameter state its meaning, its unit, its limits and its allowed values, exactly as the schema has them. Never invent a limit.",
     inputs={"schema": "Tool schema (JSON)", "note": "What the tool does"},
     samples={"Schedule a payment": {"schema": json.dumps(PAY), "note": "Schedules a payment in US dollars to a payee the customer already has. It does not add new payees."},
              "Block a card": {"schema": json.dumps(CARD), "note": "Blocks a card at once. Cannot be undone, a new card must be ordered."}})
def run(x, engine, body):
    schema = json.loads(x.schema)
    props = schema["parameters"]["properties"]
    if not all(isinstance(v, dict) for v in props.values()):
        raise ValueError("every argument in the schema needs its own { }")
    body.fact("What the schema enforces", ["%s: %s" % (k, json.dumps(v)) for k, v in props.items()])

    def test(a):
        docs = {p["name"]: p["description"] for p in a["parameters"]}
        body.check("Every argument is described", set(docs) == set(props), "missing: %s" % ", ".join(set(props) - set(docs)) if set(props) - set(docs) else "")
        for k, spec in props.items():
            said = docs.get(k, "").replace(",", "")
            needs = [str(spec[b]) for b in ("minimum", "maximum") if b in spec] + spec.get("enum", [])
            lost = [n for n in needs if not re.search(r"(?<![\w.])%s(?!\w|\.\d)" % re.escape(n), said)]
            if needs:
                body.check("%s states its limits" % k, not lost, "not mentioned: " + ", ".join(lost) if lost else "")
        try:
            call = json.loads(a["example_call_json"])
            errors = watch.strict_validate(schema, call) if isinstance(call, dict) else ["the example call is not a set of arguments"]
        except ValueError:
            errors = ["the example call is not JSON"]
        body.check("The example call is valid", not errors, "; ".join(map(str, errors)))
    a = engine.until("Tool: %s\nNote: %s\nSchema: %s\n\nexample_call_json holds only the arguments." % (schema["name"], x.note, x.schema),
                     {"use_when": str, "do_not_use_when": str, "parameters": [{"name": tuple(props), "description": str}], "example_call_json": str}, test)
    body.finish("Description ready", "%s\nNot for: %s\n%s\nExample: %s" % (a["use_when"], a["do_not_use_when"],
                "\n".join("- %s: %s" % (p["name"], p["description"]) for p in a["parameters"]), a["example_call_json"]), held="Fix these first")
