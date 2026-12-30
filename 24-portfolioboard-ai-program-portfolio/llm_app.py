"""Steering Note Checker. A status note says green; the engine reads its tone and the body reads the evidence."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, cite, project

boards = project(__file__, "step_04_with_portfolioboard")
ROWS = {}


def board():
    if not ROWS:
        ROWS.update({r["program_id"]: r for r in boards.build_board(boards.load_all())["rows"]})
    return ROWS


@app(__file__, emoji="🚥", name="Steering Note Checker", group="Governance and audit",
     line="Compares what a program's status note says with what its evidence shows, before the steering meeting",
     engine_does="Finds the sentence where the note is vague, and turns it into a question for the owner",
     body_does="Recomputes the status from evidence dates and blocked dependencies",
     system="You help a steering committee read status notes. Decide the colour the note claims. Find the sentence that avoids saying something and ask one direct question about it. Be polite and specific.",
     inputs={"program_id": "Program (P-01 to P-24)", "note": "The status note"},
     samples={"Confident, with a soft spot": {"program_id": "P-03", "note": "Dispute case summarizer is progressing well and the team is energised. We are green overall. The platform approval we rely on is expected soon. Benefits remain on track."},
              "A plain note": {"program_id": "P-02", "note": "Enterprise model gateway is live for all planned teams. Status green. All gate evidence was refreshed this quarter. No dependency is open."}})
def run(x, engine, body):
    r = board().get(x.program_id.strip().upper())
    if not r:
        return body.hold("Unknown program", "Pick a program from P-01.")
    waiting = [i["program_id"] for i in r["blocked_by"]]
    body.fact("What the evidence shows: %s" % r["board"], ["evidence %s" % str(r["evidence_status"]).lower(), "waiting for %s" % (", ".join(waiting) or "nobody"), "%d stale evidence items" % len(r["stale"])])
    # The engine never sees the evidence. When it did, it reported the evidence's colour as the note's own.
    said = {c for c in ("GREEN", "AMBER", "RED") if re.search(r"\b%s\b" % c, x.note, re.I)}

    def test(a):
        body.check("The sentence is in the note", cite(a["vague_sentence"], x.note), a["vague_sentence"])
        body.check("The colour is the one the note uses", not said or a["claimed"] in said, "read %s, the note says %s" % (a["claimed"], ", ".join(sorted(said)) or "no colour"))
    a = engine.until("Status note:\n%s" % x.note,
                     {"claimed": ("GREEN", "AMBER", "RED"), "vague_sentence": str, "question_for_the_owner": str},
                     test)
    body.check("The note and the evidence agree", a["claimed"] == r["board"], "note says %s, evidence says %s" % (a["claimed"], r["board"]))
    body.finish("The note holds: " + r["board"], "Nothing in the evidence contradicts it.", held="Ask this in the meeting: " + a["question_for_the_owner"])
