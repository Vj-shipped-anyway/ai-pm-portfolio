"""Fallback Drill Writer. If the AI went down now, would people cope? The engine writes the drill; the body scores the last ones."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, load, rows

DRILLS = rows(load(__file__, "drills.csv"))
KINDS = tuple(dict.fromkeys(d["scenario"] for d in DRILLS))
TARGET = 60


@app(__file__, emoji="🧯", name="Fallback Drill Writer", group="Agents and tools",
     line="Writes a surprise drill for the day your AI goes down, built from what went wrong last time",
     engine_does="Writes the scenario minute by minute, and aims it at the weakness the last drill showed",
     body_does="Finds that weakness in the drill log and checks the drill has a pass mark and a way to stop",
     system="You design failure drills for bank teams that rely on AI. Realistic, safe, and possible in one hour. Write five steps, one short sentence each, and name the role that acts. Start at minute 0. The pass mark must be measurable in minutes. Say how to stop the drill if real customers are affected.",
     inputs={"scenario": "Scenario (%s)" % ", ".join(k.replace("_", " ") for k in KINDS), "team": "Team that takes part"},
     samples={"The AI is switched off": {"scenario": "full switch off", "team": "Card disputes: 12 agents and a shift lead"},
              "Switching back on": {"scenario": "recovery return", "team": "Loan operations: 6 people and an engineer on call"}})
def run(x, engine, body):
    key = x.scenario.strip().lower().replace(" ", "_")
    past = [d for d in DRILLS if d["scenario"] == key]
    if not past:
        return body.hold("Unknown scenario", "Pick one of: " + ", ".join(k.replace("_", " ") for k in KINDS))
    history = ["%s: %s" % (d["drill_id"], "passed in %s minutes, rules %s days old" % (d["minutes_to_fallback"], d["rules_version_age_days"]) if d["success"] == "yes" else "failed, " + d["failure_reason"]) for d in past]
    body.fact("Earlier drills", history)
    failed = [d["failure_reason"] for d in past if d["success"] != "yes"]
    aim = failed[-1] if failed else "recovery slower than %d minutes" % TARGET

    def test(a):
        t = [s["minute"] for s in a["steps"]]
        body.check("Steps run in order inside an hour", t and t[0] == 0 and t == sorted(t) and t[-1] <= 60, ", ".join(map(str, t)))
        body.check("The pass mark is %d minutes or less" % TARGET, 0 < a["pass_if_done_within_minutes"] <= TARGET, a["pass_if_done_within_minutes"])
        body.check("It can be stopped", len(a["how_to_stop"].split()) >= 4 and re.search(r"customer|stop|cancel|abort|halt", a["how_to_stop"], re.I), a["how_to_stop"])
        story = " ".join(s["what_happens"] for s in a["steps"]).lower()
        body.check("The steps really test that weakness", any(w[:6] in story for w in re.findall(r"[a-z]{5,}", aim.lower()) if w not in ("minutes", "slower")), aim)
        body.check("Every step has someone who acts", all(s["who"].strip() for s in a["steps"]))
    a = engine.until("Scenario: %s\nTeam: %s\nEarlier drills:\n%s\n\nMake the drill test this weakness: %s" % (x.scenario, x.team, "\n".join(history), aim),
                     {"steps": [{"minute": int, "who": str, "what_happens": str}], "pass_if_done_within_minutes": int, "how_to_stop": str}, test)
    body.finish("Drill ready. It tests: " + aim, ["Minute %d, %s: %s" % (s["minute"], s["who"], s["what_happens"]) for s in a["steps"]] + ["Pass: done within %d minutes" % a["pass_if_done_within_minutes"], "Stop: " + a["how_to_stop"]], held="Fix the drill first")
