"""Long Document Tester. Hides a question in a policy manual with a trap next to it, and shows whether your engine falls for it."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, cite, project

needle = project(__file__, "harness")
PROBES = {p["probe_id"]: p for p in needle.load_probes()}
MANUAL = needle.load_manuals()["manual_040p"]
MANUAL = MANUAL["text"] if isinstance(MANUAL, dict) else MANUAL
PAGES = MANUAL[:6000] + "\n\n[pages left out]\n\n" + MANUAL[68613:]


@app(__file__, emoji="🪡", name="Long Document Tester", group="Evals and releases",
     line="Asks your model a question whose real answer is changed by a footnote or an amendment pages later",
     engine_does="Reads the manual pages and answers with the clause that settles it",
     body_does="Knows the right answer and the trap, and names the mistake if the engine makes it",
     system="You answer from a bank policy manual. An amendment near the end replaces the original clause. A numbered note can carve out an exception. Check both before you answer. For a yes or no question answer only yes or no; otherwise answer with only the value.",
     inputs={"question_id": "Test question (such as L040-SUP-000-1)"},
     samples={"An amendment replaced the rule": {"question_id": "L040-SUP-000-1"}, "A footnote carves out an exception": {"question_id": "L040-EXC-000-1"}})
def run(x, engine, body):
    p = PROBES.get(x.question_id.strip())
    if not p or p["manual_id"] != "manual_040p" or float(p["position_pct"]) > 6:
        return body.hold("Pick another question", "Use a question near the start of the 40 page manual, such as L040-SUP-000-1.")
    body.fact("The question", p["question"])
    a = engine.ask("Manual pages:\n%s\n\nQuestion: %s" % (PAGES, p["question"]),
                   {"original_clause": str, "amendment_or_note_that_applies": str, "answer": str})
    body.check("The clause it quotes is in the manual", cite(a["original_clause"], PAGES), a["original_clause"])
    right = needle.score(a["answer"], p["expected_answer"])
    trap = needle.score(a["answer"], p["trap_answers"]) if p["trap_answers"] else False
    body.check("The answer is right", right, "%s. The right answer is %s%s" % (a["answer"], p["expected_answer"], ", so it took the old rule" if trap else ""))
    body.finish("Passed: " + p["expected_answer"], a["amendment_or_note_that_applies"], held="This model misses fine print")
