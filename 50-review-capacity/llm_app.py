"""Review Desk Planner. The engine reads how a review team works; the body sizes the team with queueing arithmetic."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, as_file, printed, project

cap = project(__file__, "review_capacity")
ASKED = {"hours_open": float, "cases_per_day": float, "handling_minutes": float, "target_wait_min": float, "target_percent_in_time": int, "current_headcount": int}
FIELDS = ("hours_open", "arrivals_per_hour", "handling_minutes", "target_wait_min", "target_share", "current_headcount")

WORDS = "zero one two three four five six seven eight nine ten eleven twelve".split()


@app(__file__, emoji="🧑‍💻", name="Review Desk Planner", group="Governance and audit",
     line="How many people does it take to check the AI's work? Describe the desk and get a number you can defend",
     engine_does="Turns a manager's description into the six numbers the calculation needs",
     body_does="Checks all six numbers against the description, then works out seats and roster from waiting times, not from averages",
     system="You read how a review desk works. A share such as nine in ten is 90 percent. Use only what is said. current_headcount is the people on the roster today.",
     inputs={"desk": "How the desk works"},
     samples={"Onboarding exceptions": {"desk": "We are open 8 hours. The AI sends us 48 onboarding cases a day and each takes about 30 minutes. Nine in ten should be picked up within 30 minutes. We have 6 people."},
              "A quiet desk": {"desk": "Open 8 hours, 16 cases a day, 10 minutes each. 90% must be picked up within 60 minutes. Three people on the roster."}})
def run(x, engine, body):
    said = {float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", x.desk)} | {i for i, w in enumerate(WORDS) if re.search(r"\b%s\b" % w, x.desk, re.I)}

    def test(a):
        for k, label in (("hours_open", "Opening hours"), ("handling_minutes", "Minutes per case"), ("target_wait_min", "Target wait"), ("current_headcount", "People on the roster")):
            body.check(label + " are in the description" if k != "target_wait_min" else label + " is in the description", a[k] in said, "%g" % a[k])
        share = a["target_percent_in_time"]
        body.check("Target share is in the description", share in said or (share % 10 == 0 and share / 10 in said and 10 in said), "%d%%" % share)
        body.check("Hours and minutes are sensible", 0 < a["hours_open"] <= 24 and 0 < a["handling_minutes"] <= 480 and a["cases_per_day"] > 0 and 0 < share < 100, "%s" % a)
        body.check("Cases per day are in the description", a["cases_per_day"] in said or a["cases_per_day"] / (a["hours_open"] or 1) in said, "%g a day" % a["cases_per_day"])
    a = engine.until("The desk:\n" + x.desk, ASKED, test)
    if body.failed:
        return body.hold("Ask the manager for the numbers")
    a["arrivals_per_hour"], a["target_share"] = a["cases_per_day"] / a["hours_open"], a["target_percent_in_time"] / 100
    row = "queue_id,hours_open,arrivals_per_hour,opening_batch,handling_minutes,handling_cv,arrival_cv,target_wait_min,target_share,max_utilization,shrinkage,current_headcount\n" \
          "desk,%g,%g,0,%g,1.0,1.0,%g,%g,0.85,0.25,%d\n" % tuple(a[k] for k in FIELDS)
    report = printed(cap.main, ["size", as_file(row, "queues.csv"), "--fail-on", "never"])
    body.fact("Assumed", "Work varies as much as its average, seats at most 85% busy, 25% of the roster away")
    body.fact("The calculation", report)
    short = re.search(r"SHORT by (\d+)", report)
    if short:
        return body.hold("The desk is short by %s" % short.group(1), report.splitlines()[1])
    body.release("The desk is staffed", report.splitlines()[1])
