"""Change Record Filler. The engine works out what evidence a change needs you to say; the body blocks what has no file behind it."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, as_file, load, printed, project, rows

gate = project(__file__, "evidence_gate")
DATA = Path(__file__).parent / "data"
ITEMS = {r["evidence_id"]: r for r in rows(load(__file__, "tier_evidence.csv"))}
FILES = load(__file__, "repo_files.txt").split()
HAS = [f for f in FILES if "/UC-003/" in f]
NOTE = "Adds a retry step to the dispute summary prompt. Evidence for UC-003, tier 3:\n" + "\n".join("%s, dated 2026-08-20" % f for f in HAS)


@app(__file__, emoji="🗳️", name="Change Record Filler", group="Governance and audit",
     line="Fills in the evidence record for an AI change from your notes, and blocks the merge if proof is missing",
     engine_does="Matches the files you mention to the evidence items the rules ask for",
     body_does="Checks each file exists, is recent enough and that none of the required items is missing",
     system="You complete change records. Match each file in the note to an evidence item by its number (E01 to E11). Copy the path and the date exactly. Leave out items the note does not mention. Never invent a path or a date.",
     inputs={"note": "What changed, and where the evidence is", "use_case": "Use case number"},
     samples={"Everything is attached": {"note": NOTE, "use_case": "UC-003"},
              "The validation is missing": {"note": "\n".join(l for l in NOTE.splitlines() if "E05" not in l and "E06" not in l) + "\nValidation is nearly done, I will add it next week.", "use_case": "UC-003"}})
def run(x, engine, body):
    a = engine.ask("Note:\n%s\n\nEvidence items:\n%s" % (x.note, "\n".join("%s %s" % (k, v["evidence_item"]) for k, v in ITEMS.items())),
                   {"declared_tier": int, "what_changed": str, "evidence": [{"item": tuple(ITEMS), "path": str, "date": str}]})
    lines = ["- [x] %s %s | ref: %s | date: %s" % (e["item"], ITEMS[e["item"]]["evidence_item"], e["path"], e["date"]) for e in a["evidence"]]
    record = "## AI change record\n\nUse case: %s\nDeclared tier: %d\n\n### Evidence\n%s\n\n### What changed\n%s\n" % (x.use_case.strip(), a["declared_tier"], "\n".join(lines), a["what_changed"])
    body.fact("The record", record)
    made_up = [e["path"] for e in a["evidence"] if e["path"] not in x.note]
    body.check("Every path comes from the note", not made_up, ", ".join(made_up))
    report = printed(gate.main, ["check", "--body", as_file(record, "body.md"), "--tiers", str(DATA / "tier_evidence.csv"), "--registry", str(DATA / "registry.csv"),
                                 "--files", str(DATA / "repo_files.txt"), "--as-of", re.search(r"\d{4}-\d\d-\d\d", load(__file__, "as_of.txt")).group(), "--fail-on", "never"])
    body.check("The gate lets it through", "decision: BLOCK" not in report, report)
    body.finish("Ready to merge", record, held="Do not merge yet")
