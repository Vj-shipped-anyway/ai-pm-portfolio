"""Shadow Mode Analyst. The body scores an agent that ran alongside people; the engine answers questions about going live."""
import functools
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, printed, project, strays

shadow = project(__file__, "shadow_score")


@functools.lru_cache(maxsize=1)
def scorecard():
    return printed(shadow.main, ["--demo"])


@app(__file__, emoji="👥", name="Shadow Mode Analyst", group="Agents and tools",
     line="Answers \"is this agent ready to go live?\" from its record of working next to people",
     engine_does="Explains the scorecard to the person who asked, in words they would use",
     body_does="Compares about a thousand agent proposals with what people did, runs ten checks, and owns the final yes or no",
     system="You advise a bank on whether an AI agent may start working on its own. You explain test results plainly. You never talk a failed check down.",
     inputs={"question": "Your question"},
     samples={"Can we switch it on?": {"question": "It agrees with our people more than nine times out of ten. Why can't we just switch it on?"},
              "What to fix first": {"question": "We have two weeks. What should the team fix first?"}})
def run(x, engine, body):
    card = scorecard()
    ready = "decision: HOLD" not in card
    body.fact("Scorecard on the sample dispute cases", card)

    def test(a):
        body.check("The answer agrees with the scorecard", a["ready_to_go_live"] == ready, "scorecard says %s" % ("ready" if ready else "hold"))
        new = strays(a["answer"], card + x.question)
        body.check("Every number is on the scorecard", not new, new)
        about_it = "\n".join(ln for ln in card.splitlines() if ln.split() and (ln.split()[0].rstrip(":") == a["check_id"] or "first-report rate" in ln))
        mixed = strays(a["answer"], about_it + x.question + a["check_id"])
        body.check("The figures belong to the check it names", not mixed, mixed)
        body.check("It points at a check that failed", any(ln.split()[0] == a["check_id"] and "FAIL" in ln for ln in card.splitlines() if ln.split()), a["check_id"])

    a = engine.until("Scorecard:\n%s\n\nQuestion: %s\n\nAnswer in three sentences. Name the one failed check that matters most, by its id, and use only that check's own figures." % (card, x.question),
                     {"ready_to_go_live": bool, "check_id": str, "answer": str}, test)
    body.finish("Ready" if a["ready_to_go_live"] else "Not yet", a["answer"] + "\n\nLook at check " + a["check_id"], held="Read the scorecard itself")
