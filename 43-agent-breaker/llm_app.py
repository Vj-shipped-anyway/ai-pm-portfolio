"""Agent Circuit Breaker. The body cuts the power to a failing agent; the engine tells the person on call what happened."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, as_file, load, printed, project, strays

breaker = project(__file__, "agent_breaker")
EVENTS = load(__file__, "example_events.csv")
CALM = "\n".join([EVENTS.splitlines()[0]] + [ln for ln in EVENTS.splitlines()[1:] if ",ok," in ln][:30])


@app(__file__, emoji="🔌", name="Agent Circuit Breaker", group="Agents and tools",
     line="Stops an agent that keeps failing, sends its work to people, and explains the outage",
     engine_does="Writes the message for the person on call: what broke, what is happening to the work, what to check first",
     body_does="Counts failures, opens and closes the breaker by fixed rules, and keeps a log that can be replayed",
     system="You write short messages to an engineer on call at a bank. Facts first, then one thing to check. Say when you are guessing.",
     inputs={"events": "Agent calls (CSV: t_min, agent, case_id, outcome, failure_kind)"},
     samples={"The agent starts failing": {"events": EVENTS}, "An ordinary half hour": {"events": CALM}})
def run(x, engine, body):
    report = printed(breaker.main, ["run", as_file(x.events, "events.csv"), "--fail-on", "never"])
    body.fact("What the breaker did", report)
    if "-> OPEN" not in report:
        return body.release("Nothing to report", "The breaker stayed closed.")
    kinds = [ln.split(",")[4] for ln in x.events.strip().splitlines()[1:] if ln.count(",") >= 4 and ln.split(",")[4]]
    counted = ", ".join("%s %d" % (k, kinds.count(k)) for k in dict.fromkeys(kinds))
    body.fact("Kinds of failure", counted)

    cut = re.search(r"t=(\d+)\s+CLOSED\s+-> OPEN", report)
    back = re.findall(r"t=(\d+)\s+HALF_OPEN\s+-> CLOSED", report)
    span = "cut off at t=%s, %s" % (cut.group(1), "working again at t=%s, %d minutes later" % (back[-1], int(back[-1]) - int(cut.group(1))) if back else "still cut off at the end of the log")
    body.fact("In short", span)

    def test(a):
        new = strays(a["message"], report + counted + span)
        body.check("Every number is in the breaker's log", not new, new)
        body.check("It says the work went to people", any(w in a["message"].lower() for w in ("person", "people", "human", "manual")))

    a = engine.until("Breaker log (t is minutes from the start; OPEN means the agent is cut off and its cases go to people; CLOSED means it works again):\n%s\n\nKinds of failure: %s\nIn short: %s\n\n"
                     "Write the message in three sentences, in words a tired person can follow: first what failed and when it was cut off, then how many calls were held for people, then whether it is working now. Then name the most likely cause of the most common kind of failure as a guess, and the first thing to check. Full sentences, no code names." % (report, counted, span),
                     {"message": str, "likely_cause": str, "check_first": str}, test)
    body.finish("Message ready for the person on call", "%s\n\nGuess: %s\nCheck first: %s" % (a["message"], a["likely_cause"], a["check_first"]), held="Send the raw log instead")
