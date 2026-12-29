"""Long Document Tester. Hides a question in a policy manual with a trap next to it, and shows whether your engine falls for it."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, cite, project

needle = project(__file__, "harness")
PROBES = {p["probe_id"]: p for p in needle.load_probes()}
MANUAL = needle.load_manuals()["manual_040p"]
MANUAL = MANUAL["text"] if isinstance(MANUAL, dict) else MANUAL
PAGES = MANUAL[:6000] + "\n\n[pages left out]\n\n" + MANUAL[68613:]


@app(__file__, emoji="🪡", name="Fine Print Tester", group="Evals and releases",
     line="Asks your model a policy question whose answer is changed by a footnote or a later amendment",
     engine_does="Reads the manual pages and answers with the clause that settles it",
     body_does="Knows the right answer and the trap, and names the mistake if the engine makes it",
     system="You answer from a bank policy manual. An amendment near the end replaces the original clause. A numbered note can carve out an exception. Check both before you answer, and quote only a note or amendment about the same product and the same fee or limit. For a yes or no question answer only yes or no; otherwise answer with only the value.",
     inputs={"question_id": "Test question (such as L040-SUP-000-1)"},
     samples={"An amendment replaced the rule": {"question_id": "L040-SUP-000-1"}, "A footnote carves out an exception": {"question_id": "L040-EXC-000-1"}})
def run(x, engine, body):
    p = PROBES.get(x.question_id.strip())
    if not p or p["manual_id"] != "manual_040p" or float(p["position_pct"]) > 6:
        return body.hold("Pick another question", "Use a question near the start of the 40 page manual, such as L040-SUP-000-1.")
    body.fact("The question", p["question"])
    body.fact("What the engine gets to read", "the first pages and the amendments, %d of the manual's %d characters" % (len(PAGES), len(MANUAL)))
    a = engine.ask("Manual pages:\n%s\n\nQuestion: %s\n\nCopy the full sentence of the clause that sets the rule, then the full sentence of any amendment, footnote or later clause that changes it. The answer is the rule as it stands today." % (PAGES, p["question"]),
                   {"full_sentence_of_the_rule": str, "full_sentence_that_changes_it": str, "answer": str})
    body.check("The clause it quotes is in the manual", cite(a["full_sentence_of_the_rule"], PAGES), a["full_sentence_of_the_rule"])
    start, end = map(int, p["evidence_spans"].split(";")[-1].split(":")[1].split("-"))
    settles, shown = MANUAL[start:end], a["full_sentence_that_changes_it"] or a["full_sentence_of_the_rule"]
    body.check("It quotes the sentence that settles it", cite(shown, settles) or cite(settles, shown), shown)

    def says(value):
        return bool(value) and re.search(r"(?<![\w,$])%s(?![\w,])" % re.escape(value), a["answer"], re.I) is not None
    trap = says(p["trap_answers"])
    right = says(p["expected_answer"]) and not trap
    body.check("The answer is right", right, "%s. The right answer is %s%s" % (a["answer"], p["expected_answer"], ", so it took the old rule" if trap else ""))
    body.finish("Passed: " + p["expected_answer"], shown, held="Failed: " + body.failed[0].split(":")[0] if body.failed else "")
