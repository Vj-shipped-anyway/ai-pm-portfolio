"""Operating Review Writer. The body checks how far a program really got; the engine writes the answer to the leader who claimed more."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import about, app, as_file, load, printed, project, strays

ops = project(__file__, "ops_model_review")
DATA = Path(__file__).parent / "data"
EVIDENCE = load(__file__, "example_evidence.csv")
PROGRAM = load(__file__, "example_programs.csv")
MODEST = PROGRAM.strip().rsplit(",", 1)[0] + ",1\n"


@app(__file__, emoji="🧱", name="Operating Review Writer", group="Governance and audit",
     line="\"We are in production.\" Checks the evidence stage by stage and writes the honest status",
     engine_does="Writes a short, fair note to the program's leader with the next three things to do",
     body_does="Works out the last stage the evidence supports and flags stale or self-signed proof",
     system="You write monthly operating reviews of AI programs. Be fair and plain. Say what the evidence supports, then exactly what is missing. Use only item numbers, dates and figures in the report. The note is three sentences of plain prose, never a list.",
     inputs={"program": "Program record (CSV)", "evidence": "Evidence on file (CSV)"},
     samples={"Claims stage 6": {"program": PROGRAM, "evidence": EVIDENCE}, "Claims stage 1": {"program": MODEST, "evidence": EVIDENCE}})
def run(x, engine, body):
    report = printed(ops.main, ["review", "--checklist", str(DATA / "checklist.csv"), "--programs", as_file(x.program, "programs.csv"), "--evidence", as_file(x.evidence, "evidence.csv"),
                                "--as-of", load(__file__, "as_of.txt").strip()[:10], "--fail-on", "never"])
    body.fact("What the evidence supports", report)
    over = "OVERCLAIM" in report
    gaps = re.findall(r"\bI\d\d\b(?=[^:\n]*: [A-Z_]+  )", report)

    def test(a):
        body.check("It says whether the claim holds", a["claim_holds"] == (not over), "it said %s" % a["claim_holds"])
        said = " ".join([a["note"]] + list(a["next_three"].values()))
        body.check("Every figure is in the report", not strays(said, report + x.program), ", ".join(strays(said, report + x.program)))
        body.check("The note is about this program", about(a["note"], report, x.program), a["note"])
        body.check("The first gap is named", not gaps or gaps[0] in said, gaps[0] if gaps else "")
    a = engine.until("Report:\n%s\n\nWrite the note to the program's leader. OVERCLAIM means the claimed stage is ahead of the evidence." % report, {"claim_holds": bool, "note": str, "next_three": {"first": str, "second": str, "third": str}}, test)
    if body.failed:
        return body.hold("Rewrite the note")
    (body.hold if over else body.release)("The claim is ahead of the evidence" if over else "The claim holds", [a["note"]] + list(a["next_three"].values()))
