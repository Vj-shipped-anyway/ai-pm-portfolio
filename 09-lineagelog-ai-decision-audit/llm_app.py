"""Decision Explainer. An examiner asks about one automated decision; the body rebuilds the record and the engine explains it plainly."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, load, rows, strays

FILES = {k: rows(load(__file__, k + ".csv")) for k in ("decisions", "models", "retrieval_sets", "outcomes")}
CASES = {d["decision_id"]: d for d in FILES["decisions"]}
NOT_ON_FILE = ["The exact prompt that was used", "The input values at the time of the decision", "The name of the person who reviewed it"]


@app(__file__, emoji="🏛️", name="Decision Explainer", group="Governance and audit",
     line="An examiner asks why the AI made one decision: rebuilds what it knew and says what was never recorded",
     engine_does="Explains the decision in plain words from the records, and nothing else",
     body_does="Joins four logs by decision number and lists the records that do not exist",
     system="You explain automated bank decisions to a bank examiner. Use only the record. Say what model decided, which documents it read and what happened later. If the record does not show why, say so directly. Never guess a reason.",
     inputs={"decision_id": "Decision number", "question": "The examiner's question"},
     samples={"Which documents did it use?": {"decision_id": "DEC_0150_20260312", "question": "Which policy documents did the system read before this decision, and which model made it?"},
              "Why was this one rejected?": {"decision_id": "DEC_0001_20260312", "question": "Why was this customer rejected, and who reviewed it?"}})
def run(x, engine, body):
    d = CASES.get(x.decision_id.strip())
    if not d:
        return body.hold("No such decision", "Try DEC_0150_20260312.")
    model = next((m for m in FILES["models"] if m["model_id"] == d["model_id"]), {})
    docs = ["%s %s" % (r["doc_id"], r["doc_version"]) for r in FILES["retrieval_sets"] if r["decision_id"] == d["decision_id"]]
    later = next((o for o in FILES["outcomes"] if o["decision_id"] == d["decision_id"]), {})
    record = {"decision": "%s, %s on %s" % (d["decision_type"], d["outcome"], d["timestamp"]), "model": "%s, version %s, risk tier %s" % (model.get("name"), model.get("snapshot_id"), model.get("tier")),
              "documents read": ", ".join(docs) or "none logged", "what happened later": "%s on %s" % (later.get("outcome_type"), later.get("outcome_date")) if later else "nothing recorded"}
    body.fact("The record", record)
    body.fact("Never recorded", NOT_ON_FILE)
    known = "%s\nNever recorded: %s" % ("\n".join("%s: %s" % kv for kv in record.items()), "; ".join(NOT_ON_FILE))

    def test(a):
        body.check("Every date and number is on record", not strays(a["answer"], known + x.question), ", ".join(strays(a["answer"], known + x.question)))
        body.check("The version of the model is named", str(model.get("snapshot_id")) in a["answer"], model.get("snapshot_id"))
        named = [w for w in a["documents_cited"] if not w.strip() or not any(w.split()[0] in doc for doc in docs)] if a["documents_cited"] else []
        body.check("Only documents on record are cited", not named, ", ".join(named))
    a = engine.until("Record:\n%s\n\nThe examiner asks: %s" % (known, x.question), {"answer": str, "documents_cited": [str], "part_we_cannot_answer": str}, test)
    body.finish("Answer for the examiner", [a["answer"], "What we cannot show: " + (a["part_we_cannot_answer"] or "nothing for this question")], held="Do not send. Check the record by hand")
