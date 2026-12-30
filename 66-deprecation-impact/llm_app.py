"""Model Retirement Planner. The body works out which systems break and when; the engine writes the ticket for the first one."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, as_file, load, printed, project, rows, strays

plan = project(__file__, "deprecation_impact")
FILES = {k: load(__file__, "example_%s.csv" % k) for k in ("features", "models", "aliases")}
USES = load(__file__, "example_usages.csv")
LATER = "\n".join(l for l in USES.splitlines() if "va-fast" not in l and "vb-mini" not in l and "ft-dispute" not in l) + "\n"


@app(__file__, emoji="🌇", name="Model Retirement Planner", group="AI cost and cloud",
     line="Your vendor is switching a model off: finds every system that breaks and writes the first ticket",
     engine_does="Writes a ticket the owning team can start on this morning",
     body_does="Traces every alias, fallback and fine-tune to its retirement date, picks the one with least time left and looks up its owner and file",
     system="You write engineering tickets for model migrations. Use only the names, dates and numbers in the report. Steps must be concrete: which file, which model, which test, who is told.",
     inputs={"usages": "Where your systems call models (CSV)", "today": "Today's date (YYYY-MM-DD)"},
     samples={"Seven places, one already late": {"usages": USES, "today": "2026-09-01"}, "Only the later ones": {"usages": LATER, "today": "2026-09-01"}})
def run(x, engine, body):
    args = ["report", "--usages", as_file(x.usages, "usages.csv"), "--policy", str(Path(__file__).parent / "data" / "policy.json"), "--as-of", x.today, "--fail-on", "never"]
    for k, text in FILES.items():
        args += ["--" + k, as_file(text, k + ".csv")]
    report = printed(plan.main, args)
    body.fact("What breaks, and when", report)
    hits = [dict(m.groupdict(), slack=int(m["slack"])) for m in re.finditer(r"^  (?P<state>LATE|TIGHT|ROOM)\s+(?P<feature>\S+) (?P<role>\S+) on (?P<model>\S+) retires (?P<date>\S+) slack (?P<slack>-?\d+) days \(needs (?P<needs>\d+)\)(?P<note>.*)$", report, re.M)]
    if not hits:
        return body.release("Nothing to move", "None of your systems call a model that is being switched off.")
    h = min(hits, key=lambda h: h["slack"])   # the least time left goes first
    feature = {f["feature_name"]: f for f in rows(FILES["features"])}[h["feature"]]
    models = {m["model_id"]: m for m in rows(FILES["models"])}
    use = next(u for u in rows(x.usages) if u["feature_id"] == feature["feature_id"] and u["role"] == h["role"])
    old = models[h["model"]]
    new = old["successor"] or models[old["base_model_id"]]["successor"]
    tuned = " It is our own fine-tuned version of %s, so it has to be trained again on the new model." % old["base_model_id"] if old["base_model_id"] else ""
    known = "%s uses %s as its %s model. The vendor switches it off on %s. There are %d days left and the move needs %d, so it is %d days %s. The replacement is %s.%s The setting is in %s. The owner is %s. It handles %s calls a month." % (
        h["feature"], h["model"], h["role"], h["date"], h["slack"] + int(h["needs"]), int(h["needs"]), abs(h["slack"]), "late" if h["slack"] < 0 else "early", new, tuned, use["config_path"], feature["owner_team"], use["monthly_calls"])
    why = "%s is switched off on %s. The move needs %d days and %d are left: %s." % (h["model"], h["date"], int(h["needs"]), h["slack"] + int(h["needs"]), "%d days short" % -h["slack"] if h["slack"] < 0 else "%d to spare" % h["slack"])
    body.fact("First ticket, chosen by days left", known)

    def test(a):
        said = " ".join(a[k] for k in ("title", "change", "tell"))   # a sample size in the test step is a suggestion, not a fact
        body.check("Every date and number is in the report", not strays(said, known + x.today), ", ".join(strays(said, known + x.today)))
        body.check("The title names the system", h["feature"].replace("-", " ") in a["title"].lower().replace("-", " "), a["title"])
        body.check("The change step names the new model", new in a["change"], a["change"])
        body.check("The test step says what to compare", re.search(r"compar|same|against|old", a["test"], re.I), a["test"])
        body.check("The tell step names the owner", feature["owner_team"] in a["tell"], a["tell"])
    a = engine.until("Facts:\n%s\n\nWrite the ticket. title names the system and the move. change says which file to edit and from which model to which. "
                     "test says how to compare the old and new model's answers before the switch. tell says who is told and what." % known, {k: str for k in ("title", "change", "test", "tell")}, test)
    body.finish(("Late: start today. " if h["slack"] < 0 else "Ticket ready. ") + a["title"], ["Owner: " + feature["owner_team"], "File: " + use["config_path"], why, "Change: " + a["change"], "Suggested test: " + a["test"], "Tell: " + a["tell"]], held="Fix the ticket")
