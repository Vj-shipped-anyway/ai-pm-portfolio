"""Dispute Intake. The engine reads the complaint; the body starts the clocks the bank must keep."""
import datetime
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, cite, project

clock = project(__file__, "dispute_clock")
DATA = Path(__file__).parent / "data"
POLICY, HOLIDAYS = clock.load_policy(str(DATA / "policy.csv")), clock.load_holidays(str(DATA / "holidays.csv"))
KINDS = {"a card payment the customer did not make": "unauthorized_card", "a transfer the customer did not make": "unauthorized_transfer",
         "charged twice": "duplicate_charge", "wrong amount or fee on the bill": "billing_error", "problem with the goods or the seller": "merchant_dispute"}
SIGNS = {"unauthorized_card": r"never|didn.t|did not|not me|stolen|lost|don.t recogni", "unauthorized_transfer": r"transfer|zelle|sent|wire", "duplicate_charge": r"twice|two|double|again|duplicate",
         "billing_error": r"wrong|fee|amount|instead of|charged me|overcharg", "merchant_dispute": r"arriv|deliver|broken|refund|seller|shop|store|cancel|answering"}   # each kind starts different deadlines


@app(__file__, emoji="⏱️", name="Dispute Intake", group="Fraud and disputes",
     line="Reads a customer's complaint, opens the dispute and starts every deadline",
     engine_does="Works out what kind of dispute it is and what is still missing from the message",
     body_does="Sets each deadline from the first contact date, counting the bank's business days and holidays",
     system="You take in card and payment disputes for a bank. Read the customer's message and record only what it says.",
     inputs={"message": "Customer's message", "received": "Date it arrived (YYYY-MM-DD)", "today": "Today (YYYY-MM-DD)"},
     samples={"Card used by someone else": {"message": "Hi, there are two payments of $212.40 at an electronics shop in Reno on my debit card. I have never been to Reno and I still have my card. Please help.",
                                            "received": "2026-09-04", "today": "2026-09-08"},
              "The sofa never came": {"message": "I paid $1,150 for a sofa from Larkhill Home in July. It was meant to arrive in 3 weeks and they stopped answering my emails.",
                                      "received": "2026-08-03", "today": "2026-09-08"}})
def run(x, engine, body):
    def test(d):
        body.check("The quote is in the message", cite(d["proof_quote"], x.message), d["proof_quote"])

        body.check("The message has words for that kind of dispute", re.search(SIGNS[KINDS[d["kind"]]], x.message, re.I), d["kind"])

    d = engine.until("Message:\n%s\n\nWhat kind of dispute is this? Copy the words that show it. Then write a two sentence reply that says the case is open and "
                     "asks for the one fact you still need." % x.message, {"kind": tuple(KINDS), "proof_quote": str, "reply": str}, test)
    kind = KINDS[d["kind"]]
    dispute = {"dispute_id": "NEW", "dispute_type": kind, "window_class": "standard", "credit_eligible": int(kind.startswith("unauthorized")),
               "dates": dict.fromkeys(clock.date_columns(POLICY))}
    dispute["dates"]["first_contact_on"] = datetime.date.fromisoformat(x.received.strip())
    clocks = clock.evaluate_all([dispute], POLICY, HOLIDAYS, datetime.date.fromisoformat(x.today.strip()))
    body.fact("Deadlines (this sample bank's policy, not the law)", ["%s: due %s, %s" % (c["clock_name"], c["due"], clock.describe(c)) for c in clocks if c["due"]])
    late = [c["clock_name"] for c in clocks if c["status"] == "breached"]
    body.check("No deadline has already passed", not late, late)
    body.finish("Case opened", "%s\n\nReply to the customer: %s" % (d["kind"].capitalize(), d["reply"]), held="A supervisor takes the case today")
