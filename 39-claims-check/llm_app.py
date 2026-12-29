"""Evidence-Backed Summary. The engine writes the highlights; the body looks up every number in the raw output."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, as_file, load, printed, project

claims = project(__file__, "claims_check")
RUN = load(__file__, "example_output.txt")


@app(__file__, emoji="🧷", name="Evidence-Backed Summary", group="Evals and releases",
     line="Writes the highlights of a test run, then refuses to publish any number the run did not print",
     engine_does="Turns raw output into three or four highlights a busy reader will finish",
     body_does="Searches the output for every number and holds the page if one is missing or a missed target is left out",
     system="You write project highlights from raw program output. Three or four short bullets. Copy every number exactly as printed, with both parts of a ratio. Never compute a percentage, a difference or a total, and never round.",
     inputs={"output": "Raw program output", "reader": "Who will read it"},
     samples={"A triage pilot": {"output": RUN, "reader": "The operations lead"},
              "A test with a bad result": {"output": "questions asked: 40\nanswered correctly: 25 of 40\nrefused when no policy applied: 39 of 40\npolicy leaks: 0\ntarget for correct answers: 28 of 40\nmedian seconds per question: 44", "reader": "A sponsor who hopes it passed"}})
def run(x, engine, body):
    def test(a):
        page = "\n".join("- 🟢 " + b.replace("\n", " ") for b in a["highlights"] + [a["worst_news"]])
        report = printed(claims.main, ["check", as_file(page, "summary.md"), "--evidence", as_file(x.output, "output.txt"), "--fail-on", "never"])
        body.check("Every number is in the output", "result: FAIL" not in report, report)
        missed = re.search(r"miss|below|short|fell|not (met|reach)|under|fail|less than|against a target|target", " ".join(a["highlights"][:1]), re.I)
        body.check("A target in the output is faced in the first highlight", "target" not in x.output.lower() or missed, a["highlights"][0] if a["highlights"] else "")
        body.check("Three or four highlights", 3 <= len(a["highlights"]) <= 4, len(a["highlights"]))
    a = engine.until("Reader: %s\n\nProgram output:\n%s\n\nIf a target was missed, say so in the first highlight." % (x.reader, x.output),
                     {"highlights": [str], "worst_news": str}, test)
    body.finish("Safe to publish", a["highlights"] + ["Worst news: " + a["worst_news"]], held="A number has no source")
