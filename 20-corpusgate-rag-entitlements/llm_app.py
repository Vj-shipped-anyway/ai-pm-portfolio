"""Permission-Aware Search. The body decides what this person may read; the engine only ever sees that."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, cite, project

gate = project(__file__, "step_04_with_corpusgate")
base = project(__file__, "step_01_no_access_control")
DATA = base.load_all()
DOCS, ACLS = DATA["docs"], gate.synced_acls(DATA)
INDEX = base.build_index({d: r["index_text"] for d, r in DOCS.items()})


@app(__file__, emoji="🔐", name="Permission-Aware Search", group="Guardrails and security",
     line="Answers from company documents, using only the ones this person is allowed to open",
     engine_does="Reads three short documents and answers with a quote",
     body_does="Works out every group the person is in, drops what they cannot open before the engine reads, and checks the quote",
     system="You answer staff questions from company documents. Use only the documents you are given.",
     inputs={"user_id": "Staff member (U001 to U040)", "question": "Question"},
     samples={"A lawyer asks": {"user_id": "U020", "question": "How often does the contract clause owner check convenience?"},
              "Same question, someone in risk": {"user_id": "U003", "question": "How often does the contract clause owner check convenience?"}})
def run(x, engine, body):
    user = x.user_id.strip().upper()
    if user not in DATA["users"]:
        return body.hold("Unknown staff member", x.user_id)
    groups = base.effective_groups(DATA, user)
    ranked = [d for d, _ in base.rank_query(INDEX, x.question)[:12]]
    allowed = [d for d in ranked if base.acl_allows(groups, ACLS[d])]
    blocked = [d for d in ranked if d not in allowed]
    body.fact("%s belongs to %d groups, counting parent groups" % (user, len(groups)), ", ".join(sorted(groups)))
    body.fact("Left out before the engine reads: %d of the 12 closest documents" % len(blocked),
              ["%s: %s" % (d, gate.explain_access(DATA, user, ACLS[d])["why"]) for d in blocked[:3]])
    if not allowed:
        return body.hold("Nothing this person can open answers it", "Ask the document owner for access.")
    shown = {d: DOCS[d]["index_text"] for d in allowed[:3]}

    def test(a):
        if not a["found"]:
            return
        body.check("The cited document was one of those shown", a["doc_id"] in shown, a["doc_id"])
        body.check("The quote is in it", cite(a["quote"], shown.get(a["doc_id"], "")), a["quote"])

    a = engine.until("Documents:\n%s\n\nQuestion: %s\n\nAnswer in one sentence and copy the sentence that proves it. If no sentence answers exactly this question, found is false and the rest is empty."
                     % ("\n\n".join("[%s] %s" % kv for kv in shown.items()), x.question), {"found": bool, "doc_id": str, "quote": str, "answer": str}, test)
    if not a["found"]:
        return body.hold("The documents this person may open do not answer it", "The search does not reveal what it left out. Ask the topic's owner.")
    body.finish("Answer", "%s\n\nSource %s: %s" % (a["answer"], a["doc_id"], a["quote"]), held="No answer it can prove")
