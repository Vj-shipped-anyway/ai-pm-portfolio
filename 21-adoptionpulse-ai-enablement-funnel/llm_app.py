"""Adoption Coach. The body finds where a team stops using the AI tool; the engine writes one message its manager can send."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import about, app, project, strays

pulse = project(__file__, "step_04_with_adoptionpulse")
UNITS = {}


def unit(name):
    if not UNITS:
        a = pulse.analyze(pulse.load_all()) if hasattr(pulse, "load_all") else pulse.analyze(pulse.load_data())
        UNITS.update({r["unit"]: r for r in a["rows"]})
    return UNITS.get(name.strip())


@app(__file__, emoji="📈", name="Adoption Coach", group="Customers and small business",
     line="You bought the licences and usage is flat: finds where the team drops off and what to do on Monday",
     engine_does="Writes a short message to the team's manager with one thing to try this week",
     body_does="Measures each step from licence to habit and picks the one with the biggest gap",
     system="You coach managers on helping their team use an AI assistant. Ask for one small action this week that fits the drop-off and the team's real work. No hype. Never name or shame individuals. Use only the numbers given.",
     inputs={"team": "Team (such as Branch Network, Collections or Payments Operations)", "work": "What the team does all day"},
     samples={"Branch staff": {"team": "Branch Network", "work": "Serving customers at the counter, opening accounts, fixing card problems"},
              "Collections staff": {"team": "Collections", "work": "Calling customers who are behind and agreeing payment plans"}})
def run(x, engine, body):
    r = unit(x.team)
    if not r:
        return body.hold("Unknown team", "Pick one of: " + ", ".join(sorted(UNITS)))
    f = r["funnel"] if "funnel" in r else r
    facts = ["%s: %s people" % (s, f[s]) for s in ("licensed", "activated", "habitual", "proficient") if s in f]
    leak = r.get("leak") or "none"
    body.fact("From licence to habit", facts)
    body.fact("Biggest drop: " + leak, r.get("action", ""))

    def test(a):
        body.check("The message fits this team", about(a["message"], x.work, facts, str(r.get("action", ""))), a["message"])
        body.check("Every number is measured", not strays(a["message"], "\n".join(facts) + str(r.get("action", ""))), ", ".join(strays(a["message"], "\n".join(facts))))
        body.check("Short enough to read", len(a["message"].split()) <= 120, "%d words" % len(a["message"].split()))
        body.check("It asks for one thing", len(a["one_action_as_a_full_sentence"].split()) >= 4 and "\n" not in a["one_action_as_a_full_sentence"], a["one_action_as_a_full_sentence"])
    a = engine.until("Team: %s. Their work: %s\n%s\nBiggest drop: %s. %s\n\nWrite the message in under 100 words." % (x.team, x.work, "\n".join(facts), leak, r.get("action", "")), {"message": str, "one_action_as_a_full_sentence": str}, test)
    body.finish("Send this to the manager", [a["message"], "This week: " + a["one_action_as_a_full_sentence"]], held="Rewrite the message")
