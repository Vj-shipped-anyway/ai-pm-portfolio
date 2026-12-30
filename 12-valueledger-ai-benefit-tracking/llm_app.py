"""AI Benefit Claim Checker. The engine takes a savings claim apart; the body recomputes it with the costs people forget."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, cite, strays

SHAPE = {"people": int, "minutes_saved_per_use": float, "uses_per_person_per_day": float, "hourly_cost_usd": float, "licence_per_person_per_month_usd": float, "claimed_yearly_usd": float,
         "sentence_that_compares_with_and_without": str, "weakest_sentence": str, "question_to_ask": str}


@app(__file__, emoji="💸", name="AI Benefit Claim Checker", group="AI cost and cloud",
     line="\"Our AI tool saves $2 million a year.\" Recomputes the claim and asks what the money was",
     engine_does="Pulls the numbers out of the claim and finds its weakest sentence",
     body_does="Redoes the arithmetic, takes off licences and asks whether anyone was compared",
     system="You check business cases for AI tools. Read numbers exactly as stated and use 0 for a number that is not given. has_comparison_group is true only if people without the tool were measured. Convert millions to a full number. question_to_ask is about something the claim leaves out, never about something it already says.",
     inputs={"claim": "The claim"},
     samples={"A big round number": {"claim": "The drafting assistant saves 12 minutes per use. 250 people use it 4 times a day. At $50 an hour that is $2.5 million a year. Licences are $32 per person per month. Users love it."},
              "A careful claim": {"claim": "We compared 200 people with the assistant to 90 without it. It saved 6 minutes per use after rework, at 3 uses a day. At $48 an hour the time is worth $748,800 a year over 260 days, before licences of $24 per person per month."}})
def run(x, engine, body):
    def test(a):
        body.check("The sentence is in the claim", cite(a["weakest_sentence"], x.claim), a["weakest_sentence"])
        used = " ".join(str(a[k]) for k in ("people", "minutes_saved_per_use", "uses_per_person_per_day", "hourly_cost_usd", "licence_per_person_per_month_usd") if a[k])
        body.check("Every number is in the claim", not strays(used, x.claim), ", ".join(strays(used, x.claim)))
    a = engine.until("Claim:\n" + x.claim, SHAPE, test)
    if body.failed or not all(a[k] for k in ("people", "minutes_saved_per_use", "uses_per_person_per_day", "hourly_cost_usd")):
        return body.hold("The claim cannot be recomputed", body.failed or a["question_to_ask"])
    hours = a["people"] * a["minutes_saved_per_use"] * a["uses_per_person_per_day"] * 260 / 60
    gross, fees = hours * a["hourly_cost_usd"], a["people"] * a["licence_per_person_per_month_usd"] * 12
    body.fact("Recomputed over 260 working days", ["{:,.0f} hours".format(hours), "time worth ${:,.0f}".format(gross), "licences ${:,.0f}".format(fees), "left over ${:,.0f}".format(gross - fees)])
    body.check("The claim matches its own numbers", a["claimed_yearly_usd"] and abs(gross - a["claimed_yearly_usd"]) <= 0.05 * gross, "claimed ${:,.0f}, recomputed ${:,.0f}".format(a["claimed_yearly_usd"], gross))
    body.check("People with and without the tool were compared", cite(a["sentence_that_compares_with_and_without"], x.claim) and re.search(r"compar|control|versus|without (it|the)|baseline", a["sentence_that_compares_with_and_without"], re.I), a["sentence_that_compares_with_and_without"] or "no sentence says so")
    rework = re.search(r"[^.]*\b(rework|correcting|fixing|cleaning up)\b[^.]*", x.claim, re.I)
    body.check("Time spent fixing its output is counted", rework, rework.group(0).strip() if rework else "the claim does not mention rework")
    body.finish("The time saving holds: ${:,.0f} after licences".format(gross - fees), "This is time, not cash. " + a["question_to_ask"], held="Do not book this as savings. Ask: " + a["question_to_ask"])
