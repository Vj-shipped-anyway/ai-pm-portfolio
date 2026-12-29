"""Model Retirement Planner. The body works out which systems break and when; the engine writes the ticket for the first one."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, as_file, load, printed, project, strays

plan = project(__file__, "deprecation_impact")
FILES = {k: load(__file__, "example_%s.csv" % k) for k in ("features", "models", "aliases")}
USES = load(__file__, "example_usages.csv")
LATER = "\n".join(l for l in USES.splitlines() if "va-fast" not in l and "vb-mini" not in l and "ft-dispute" not in l) + "\n"


@app(__file__, emoji="🌇", name="Model Retirement Planner", group="AI cost and cloud",
     line="Your vendor is switching a model off: finds every system that breaks and writes the first ticket",
     engine_does="Writes a ticket the owning team can start on this morning",
     body_does="Traces every alias, fallback and fine-tune to its retirement date and counts the days left",
     system="You write engineering tickets for model migrations. Use only the names, dates and numbers in the report. Steps must be concrete: which file, which model, which test, who is told.",
     inputs={"usages": "Where your systems call models (CSV)", "today": "Today's date (YYYY-MM-DD)"},
     samples={"Seven places, one already late": {"usages": USES, "today": "2026-09-01"}, "Only the later ones": {"usages": LATER, "today": "2026-09-01"}})
def run(x, engine, body):
    args = ["report", "--usages", as_file(x.usages, "usages.csv"), "--policy", str(Path(__file__).parent / "data" / "policy.json"), "--as-of", x.today, "--fail-on", "never"]
    for k, text in FILES.items():
        args += ["--" + k, as_file(text, k + ".csv")]
    report = printed(plan.main, args)
    body.fact("What breaks, and when", report)
    known = report + "\n" + x.usages + "\n" + FILES["models"] + x.today
    paths = [l.split(",")[4] for l in x.usages.splitlines()[1:] if l.count(",") >= 7]

    def test(a):
        body.check("The file it names exists", a["config_file"].strip() and any(a["config_file"] in p or p in a["config_file"] for p in paths if p), a["config_file"])
        said = " ".join([a["title"], a["why_now"]] + a["steps"])
        body.check("Every date and number is in the report", not strays(said, known), ", ".join(strays(said, known)))
        body.check("It includes a test step", any("test" in s.lower() or "eval" in s.lower() for s in a["steps"]))
    a = engine.until("Report:\n%s\n\nWhere models are called:\n%s\n\nWrite the ticket for the most urgent line under hits (LATE first, then the smallest slack)." % (report, x.usages),
                     {"title": str, "owner_team": str, "config_file": str, "why_now": str, "steps": [str]}, test)
    late = "decision: LATE" in report
    body.finish(("Late: start today. " if late else "Ticket ready. ") + a["title"], [a["why_now"], "File: " + a["config_file"]] + a["steps"], held="Fix the ticket")
