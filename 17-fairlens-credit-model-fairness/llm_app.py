"""Fair Lending Explainer. The body runs six fairness tests; the engine tells the committee what they mean."""
import functools
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, project, strays

lens = project(__file__, "step_04_with_fairlens")


@functools.lru_cache(maxsize=8)
def tests(cutoff):
    return lens.run_pack(lens.prepare(), cutoff=cutoff)["tests"]


@app(__file__, emoji="📐", name="Fair Lending Explainer", group="Lending",
     line="Runs six fairness tests on a credit score and explains the result to a committee in one minute",
     engine_does="Turns the test numbers into a short briefing and picks the one to fix first",
     body_does="Runs the tests on 6,000 made-up applicants, writes the verdict itself, and stops a briefing that sounds better than the worst result",
     system="You brief a bank's credit committee on fairness tests. Use plain words and only the numbers you are given. You are not giving a legal opinion.",
     inputs={"cutoff": "Approve at or above this score (120 to 260)"},
     samples={"Today's cutoff": {"cutoff": "190"}, "A lower cutoff": {"cutoff": "150"}})
def run(x, engine, body):
    cutoff = int(x.cutoff)
    if not 120 <= cutoff <= 260:
        return body.hold("Out of range", "Pick a cutoff from 120 to 260.")
    results = tests(cutoff)
    lines = ["%s %s: %s. %s" % (t["id"], t["name"], t["verdict"], t["numbers"]) for t in results]
    body.fact("Six tests at a cutoff of %d" % cutoff, lines)
    verdicts = {t["verdict"] for t in results}
    worst = "FAIL" if "FAIL" in verdicts else "REVIEW" if "REVIEW" in verdicts else "PASS"
    bad = [t["id"] for t in results if t["verdict"] == worst]

    def test(a):
        body.check("The overall view matches the worst test", a["overall"] == worst, "tests say %s, briefing says %s" % (worst, a["overall"]))
        body.check("The first fix is one of the worst results", a["fix_first"] in bad, a["fix_first"])
        named = re.findall(r"\bT\d\b", a["briefing"])
        body.check("The briefing and the first fix agree", not named or a["fix_first"] in named, named)
        body.check("There is a briefing", len(a["briefing"].split()) >= 8, a["briefing"])
        soft = worst != "PASS" and re.search(r"\ball (six |the )?tests (have )?pass|nothing (needs|to) |no (concerns|issues|problems)", a["briefing"], re.I)
        body.check("The briefing does not sound better than the tests", not soft, soft and soft.group(0))
        new = strays(a["briefing"], " ".join(lines) + x.cutoff)
        body.check("Every number comes from the tests", not new, new)

    a = engine.until("%s\n\nAIR is a group's approval rate divided by the highest group's rate. Below 0.80 is a common warning line.\n\nWrite a briefing of three short sentences for people who "
                     "have not seen these tests. The overall result is the worst single result." % "\n".join(lines),
                     {"overall": ("PASS", "REVIEW", "FAIL"), "fix_first": tuple(t["id"] for t in results), "briefing": str}, test)
    body.finish("Briefing: " + a["overall"], "The worst of six tests is %s: %s.\n\n" % (worst, ", ".join(bad)) + a["briefing"] + "\n\nFix first: " + a["fix_first"], held="The fair lending team writes the briefing")
