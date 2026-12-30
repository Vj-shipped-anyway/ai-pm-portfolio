"""Dispute Intake. The engine reads the complaint; the body starts the clocks the bank must keep."""
import datetime
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import about, app, project, strays

clock = project(__file__, "dispute_clock")
DATA = Path(__file__).parent / "data"
POLICY, HOLIDAYS = clock.load_policy(str(DATA / "policy.csv")), clock.load_holidays(str(DATA / "holidays.csv"))
KINDS = {"unauthorized_card": "A card payment the customer did not make", "unauthorized_transfer": "A transfer the customer did not make",
         "duplicate_charge": "Charged twice", "billing_error": "Wrong amount or fee on the bill", "merchant_dispute": "Problem with the goods or the seller"}
SIGNS = {"unauthorized_card": r"never|didn.t|did not|not me|stolen|lost|don.t recogni", "unauthorized_transfer": r"transfer|zelle|sent|wire", "duplicate_charge": r"twice|two|double|again|duplicate",
         "billing_error": r"wrong|fee|amount|instead of|charged me|overcharg", "merchant_dispute": r"arriv|deliver|broken|refund|seller|shop|store|cancel|answering"}   # each kind starts different deadlines

ASK = {"unauthorized_card": "Is there any other payment on the card that was not yours?", "unauthorized_transfer": "Did anyone ask you for a passcode or to move the money?", "duplicate_charge": "What are the dates of the two charges?",
       "billing_error": "What amount did you agree to pay?", "merchant_dispute": "Can you send us the order confirmation and your last message to the seller?"}


def kind_of(d):
    """The engine answers plain questions. This rule turns them into the dispute type, because the type sets the deadlines."""
    if d["customer_denies_making_the_payment"]:   # outranks the rest: two payments nobody made are fraud, not a double charge
        return "unauthorized_transfer" if d["paid_by"] == "transfer" else "unauthorized_card"
    others = [k for k, f in (("merchant_dispute", "goods_missing_faulty_or_seller_silent"), ("duplicate_charge", "one_purchase_taken_twice"), ("billing_error", "wrong_amount_or_fee")) if d[f]]
    return others[0] if len(others) == 1 else ""


@app(__file__, emoji="⏱️", name="Dispute Intake", group="Fraud and disputes",
     line="Reads a customer's complaint, opens the dispute and starts every deadline",
     engine_does="Works out what happened to the customer and writes the reply that asks for the missing fact",
     body_does="Turns those answers into one dispute type, then sets each deadline from the first contact date, counting the bank's business days and holidays",
     system="You take in card and payment disputes for a bank. Read the customer's message and record only what it says.",
     inputs={"message": "Customer's message", "received": "Date it arrived (YYYY-MM-DD)", "today": "Today (YYYY-MM-DD)"},
     samples={"Card used by someone else": {"message": "Hi, there are two payments of $212.40 at an electronics shop in Reno on my debit card. I have never been to Reno and I still have my card. Please help.",
                                            "received": "2026-09-04", "today": "2026-09-08"},
              "The sofa never came": {"message": "I paid $1,150 for a sofa from Larkhill Home in July. It was meant to arrive in 3 weeks and they stopped answering my emails.",
                                      "received": "2026-08-03", "today": "2026-09-08"}})
def run(x, engine, body):
    def test(d):
        kind = kind_of(d)
        body.check("The answers point to one kind of dispute", kind, KINDS.get(kind, "none, or more than one"))
        if kind:
            body.check("The message has words for that kind of dispute", re.search(SIGNS[kind], x.message, re.I), KINDS[kind])

    d = engine.until("Message:\n%s\n\nAnswer each question from the message." % x.message, {"customer_denies_making_the_payment": bool, "goods_missing_faulty_or_seller_silent": bool, "one_purchase_taken_twice": bool, "wrong_amount_or_fee": bool, "paid_by": ("card", "transfer", "not said")}, test)
    kind = kind_of(d)
    if not kind or body.failed:
        return body.hold("A person reads this one", "The message does not point to one clear kind of dispute.")
    r = engine.until("Message:\n%s\n\nWrite a reply to this customer in two or three sentences. Name what they told us, say their case is open, and ask this: %s" % (x.message, ASK[kind]), {"reply": str},
                     lambda r: (body.check("The reply asks the question we need answered", "?" in r["reply"] and about(r["reply"], ASK[kind]), r["reply"]),
                                body.check("The reply is about this message", about(r["reply"], x.message)), body.check("Every number in the reply came from the customer", not strays(r["reply"], x.message), strays(r["reply"], x.message)),
                                body.check("The reply promises no money and claims none was paid", not re.search(r"\b(will|shall|guarantee\w*|have|has been|already)\b[^.]*\b(refund|credit|reimburse|get your money|return)", r["reply"], re.I), "")))
    dispute = {"dispute_id": "NEW", "dispute_type": kind, "window_class": "standard", "credit_eligible": int(kind.startswith("unauthorized")),
               "dates": dict.fromkeys(clock.date_columns(POLICY))}
    dispute["dates"]["first_contact_on"] = datetime.date.fromisoformat(x.received.strip())
    clocks = clock.evaluate_all([dispute], POLICY, HOLIDAYS, datetime.date.fromisoformat(x.today.strip()))
    body.fact("Deadlines (this sample bank's policy, not the law)", ["%s: due %s, %s" % (c["clock_name"], c["due"], clock.describe(c)) for c in clocks if c["due"]])
    late = [c["clock_name"] for c in clocks if c["status"] == "breached"]
    body.check("No deadline has already passed", not late, late)
    body.finish("Case opened", "%s\n\nReply to the customer: %s" % (KINDS[kind], r["reply"]), held="A supervisor takes the case today")
