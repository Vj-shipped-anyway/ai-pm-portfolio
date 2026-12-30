"""Evidence-Backed Summary. The engine writes the highlights; the body looks up every number in the raw output."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, as_file, load, printed, project, strays

claims = project(__file__, "claims_check")
RUN = load(__file__, "example_output.txt")


@app(__file__, emoji="🧷", name="Evidence-Backed Summary", group="Evals and releases",
     line="Writes the highlights of a test run, then refuses to publish any number the run did not print",
     engine_does="Turns raw output into three highlights a busy reader will finish",
     body_does="Ties each sentence to one line of the output, and holds the page if a number moved, a target was invented or a missed one was left out",
     system="You write project highlights from raw program output. Copy every number exactly as printed, with both parts of a ratio. Never compute a percentage, a difference or a total, and never round.",
     inputs={"output": "Raw program output", "reader": "Who will read it"},
     samples={"A triage pilot": {"output": RUN, "reader": "The operations lead"},
              "A test with a bad result": {"output": "questions asked: 40\nanswered correctly: 25 of 40\nrefused when no policy applied: 39 of 40\npolicy leaks: 0\ntarget for correct answers: 28 of 40\nmedian seconds per question: 44", "reader": "A sponsor who hopes it passed"}})
def run(x, engine, body):
    lines = tuple(dict.fromkeys(ln.strip() for ln in x.output.splitlines() if re.search(r"\d", ln)))
    if len(lines) < 3:
        return body.hold("Too little output to summarise", "It needs at least three lines with a number in them.")
    targets = "\n".join(ln for ln in lines if "target" in ln.lower())

    def test(a):
        picks = [a["worst_news"], a["second"], a["third"]]
        page = "\n".join("- 🟢 " + p["sentence"].replace("\n", " ") for p in picks)
        report = printed(claims.main, ["check", as_file(page, "summary.md"), "--evidence", as_file(x.output, "output.txt"), "--fail-on", "never"])
        body.check("Every number is in the output", "result: FAIL" not in report, report)
        for p in picks:
            loose = strays(p["sentence"], p["output_line"] + "\n" + targets)
            body.check("The number belongs to its line: " + p["output_line"], not loose and re.search(r"\d", p["sentence"]), loose or p["sentence"])
            judged = re.search(r"\b(target|goal|miss\w*|expect\w*|fell short|falling short)\b", p["sentence"], re.I)
            body.check("No target is claimed that the output does not state", targets or not judged, judged.group(0) if judged else "none claimed")
        body.check("A target in the output is faced in the worst news", not targets or re.search(r"target|miss|short|below", a["worst_news"]["sentence"], re.I), a["worst_news"]["sentence"])
        body.check("Three different lines", len({p["output_line"] for p in picks}) == 3)

    pick = {"output_line": lines, "sentence": str}
    a = engine.until("Reader: %s\n\nProgram output:\n%s\n\nPick the three lines this reader must see and turn each into one plain sentence with its number. %s"
                     % (x.reader, x.output, "A target is stated. In worst_news give the number reached, the target and whether it was missed, all in one sentence." if targets else "No target is stated, so do not say one was met or missed."),
                     {"worst_news": pick, "second": pick, "third": pick}, test)
    body.finish("Figures match. A target was missed" if targets and re.search(r"miss|short|below", a["worst_news"]["sentence"], re.I) else "Every figure matches the output", ["Worst news: " + a["worst_news"]["sentence"], a["second"]["sentence"], a["third"]["sentence"]], held="Rewrite this before you publish it")
