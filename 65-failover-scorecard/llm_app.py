"""Failover Drill Reader. The engine reads a drill write-up and fills in the record; the body decides whether it counts."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, as_file, cite, load, printed, project, rows

card = project(__file__, "failover_scorecard")
SERVICES, DRILLS = load(__file__, "example_services.csv"), load(__file__, "example_drills.csv")
KNOWN = {s["service_id"]: s for s in rows(SERVICES)}


def line(report, sid):
    return next((l.strip() for l in report.splitlines() if " %s " % sid in l), "")


def score(extra=""):
    return printed(card.main, ["check", as_file(SERVICES, "services.csv"), as_file(DRILLS.rstrip("\n") + "\n" + extra, "drills.csv"), "--as-of", "2026-10-24", "--fail-on", "never"])


@app(__file__, emoji="🪂", name="Failover Drill Reader", group="AI cost and cloud",
     line="\"The failover test went well.\" Reads the write-up and says whether it proves anything",
     engine_does="Finds what was really tested, how long recovery took and what quietly failed",
     body_does="Applies the readiness rules: only a live drill, on the current version, inside the time limit counts",
     system="You read disaster recovery test reports. live means real traffic moved. tabletop means people talked it through. If any part had to be done by hand or did not come back, the outcome is fail. Quote the sentence that decides it. Dates as YYYY-MM-DD.",
     inputs={"service_id": "Service (S01 to S08)", "writeup": "Drill write-up"},
     samples={"It was only a meeting": {"service_id": "S05", "writeup": "On 2026-10-12 the onboarding team walked through the region failover for identity checks. Everyone knew their role and we agreed recovery would take about 20 minutes. A very successful session."},
              "It really moved": {"service_id": "S03", "writeup": "On 2026-10-15 we moved live card authorisation traffic to region-b. The switch was applied this time. All authorisations were served from region-b after 24 minutes and nothing was done by hand."}})
def run(x, engine, body):
    s = KNOWN.get(x.service_id.strip().upper())
    if not s:
        return body.hold("Unknown service", "Pick S01 to S08.")
    sid = s["service_id"]
    body.fact("%s before this drill" % s["name"], line(score(), sid) or "ready")
    a = engine.until("Service: %s, recovery limit %s minutes, second region %s.\n\nWrite-up:\n%s" % (s["name"], s["rto_target_min"], s["secondary_region"], x.writeup),
                     {"date": str, "type": ("live", "tabletop"), "outcome": ("pass", "fail"), "minutes_to_recover": int, "deciding_sentence": str},
                     lambda a: [body.check("The sentence is in the write-up", cite(a["deciding_sentence"], x.writeup), a["deciding_sentence"]), body.check("The date is in the write-up", a["date"] in x.writeup, a["date"]),
                                body.check("A live drill rests on a sentence about live traffic", a["type"] == "tabletop" or re.search(r"\b(live|traffic|production)\b", a["deciding_sentence"], re.I), a["type"])])
    if body.failed:
        return body.hold("Read the write-up again")
    record = "D99,%s,%s,%s,region_failover,%s,%s,%s,%s,%s\n" % (sid, a["date"], a["type"], s["secondary_region"], s["config_version"], a["minutes_to_recover"] if a["type"] == "live" and a["outcome"] == "pass" else "", a["outcome"], "see write-up" if a["outcome"] == "fail" else "")
    after = line(score(record), sid)
    body.fact("After this drill", after or "ready")
    body.check("This drill proves the service can recover", not after, after)
    body.finish("%s is ready" % s["name"], a["deciding_sentence"], held="Still not proved. Run a live drill")
