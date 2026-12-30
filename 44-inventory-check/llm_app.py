"""Inventory Record Builder. The engine pulls an AI system's record out of scattered notes; the body refuses blanks and guesses."""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, as_file, printed, project

inv = project(__file__, "inventory_check")
NOTES = """From the build team: AI-906 is the new vendor contract summariser, live since August. It uses vendor-a-large-2026-03 through the vendor's API.
From procurement: Priya Nair in Procurement owns it. It reads supplier contracts, which are confidential. Staff only, no customers.
From engineering: Tomas Reyes keeps it running. Last reviewed 2026-08-12, risk tier 2. Test results are EV-3120, last run 2026-08-05."""


@app(__file__, emoji="📇", name="Inventory Record Builder", group="Governance and audit",
     line="Builds the official record of an AI system from emails and notes, and leaves a gap where nobody knew",
     engine_does="Finds each field of the record in the notes",
     body_does="Checks that names, dates, the model, the tier and the data class are really in the notes, lists what the engine only inferred, and runs the inventory rules",
     system="You build inventory records from notes. If the notes do not say something, write UNKNOWN. A name with a version date in it, such as acme-large-2026-01, is the model_id. Never guess an owner, a model or a date. agentic means the notes say it takes actions such as sending or paying. generative means it writes, summarises, reads or chats.",
     inputs={"notes": "Emails and notes about the system"},
     samples={"Three helpful emails": {"notes": NOTES},
              "Nobody knows who runs it": {"notes": "Found in the traffic logs: AI-907, some kind of chat helper the branches use, looks like vendor-b-chat-2026-07 over the vendor API. Marketing says they did not buy it. It seems to be in production. No review on file that I can find."}})
def run(x, engine, body):
    shape = {"system_id": str, "name": str, "kind": inv.ENUMS["kind"] + ("UNKNOWN",), "status": inv.ENUMS["status"] + ("UNKNOWN",), "business_owner": str, "technical_owner": str,
             "risk_tier": int, "purpose": str, "provider_type": inv.ENUMS["provider_type"] + ("UNKNOWN",), "model_id": str,
             "data_class": inv.ENUMS["data_class"] + ("UNKNOWN",), "customer_facing": ("yes", "no", "UNKNOWN"), "last_reviewed": str, "evaluation_ref": str, "last_evaluated": str}
    a = engine.ask("Notes:\n%s\n\nUse 0 for risk_tier if it is not stated. Dates as YYYY-MM-DD." % x.notes, shape)
    for k in ("system_id", "business_owner", "technical_owner", "model_id", "last_reviewed", "evaluation_ref", "last_evaluated"):
        if a[k] != "UNKNOWN":
            body.check("%s is in the notes" % k.replace("_", " "), a[k].split(",")[0].split(" in ")[0].strip() in x.notes, a[k])
    if a["risk_tier"]:
        body.check("The risk tier is in the notes", re.search(r"tier\s*:?\s*%d\b" % a["risk_tier"], x.notes, re.I), a["risk_tier"])
    if a["data_class"] != "UNKNOWN":
        body.check("The data class is in the notes", a["data_class"] in x.notes.lower(), a["data_class"])
    body.fact("Inferred by the engine, not copied. Confirm these", {k: a[k] for k in ("kind", "status", "provider_type", "customer_facing", "purpose")})
    record = {k: v for k, v in a.items() if v not in ("UNKNOWN", 0, "")}
    report = printed(inv.main, ["check", as_file(json.dumps([record]), "inventory.json"), "--as-of", inv.DEMO_AS_OF, "--fail-on", "never"])
    body.fact("Record", record)
    body.check("The inventory accepts it", "decision: FAIL" not in report, report)
    body.finish("Record ready to file", record, held="Ask these before you file it")
