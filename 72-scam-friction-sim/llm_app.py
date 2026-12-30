"""Scam Call Interrupter. The engine recognises the story; the body decides how hard to stop the payment."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import about, app, number, project

sim = project(__file__, "scam_friction_sim")
POLICY = sim.policy_score(hold_score=6, warn_score=3)
STORY = {"someone_contacted_them_and_told_them_to_pay": "someone contacted them and told them to pay", "they_are_told_to_hurry_or_keep_it_secret": "they are being hurried or told to keep it secret",
         "they_say_it_goes_to_a_safe_account": "the money is being moved to keep it safe, which a bank never asks for", "a_quick_or_certain_profit_is_promised": "a quick or certain profit is promised",
         "the_payee_wants_gift_cards_or_crypto": "the payee wants gift cards or crypto", "bank_details_changed_recently": "the bank details changed recently"}
PHRASES = r"safe account|gift card|crypto|bitcoin|keep (it|this) secret|don.t tell|police|tax office|remote|bank (told|called|said)|never met|guarantee|urgent"
RANK = ["PASS", "WARN", "HOLD"]


@app(__file__, emoji="📵", name="Scam Call Interrupter", group="Fraud and disputes",
     line="Steps in when a customer is being talked into a payment, with a message that breaks the spell",
     engine_does="Answers six plain questions about the customer's story and writes the message that makes them stop and check",
     body_does="Scores the payment itself. The engine can add friction but can never take it away",
     system="You protect bank customers from scams. You are kind and short, and you never blame the customer.",
     inputs={"reason": "What the customer says the payment is for", "amount": "Amount in dollars", "usual_amount": "Their usual payment in dollars",
             "payee_age_days": "Days since the payee was added", "on_a_call": "On a phone call now? (yes or no)"},
     samples={"Moving money to a \"safe account\"": {"reason": "The bank's fraud team called me. They said my account is under attack and I must move my savings to a safe account right now.",
                                                    "amount": "4800", "usual_amount": "150", "payee_age_days": "0", "on_a_call": "yes"},
              "Paying the plumber": {"reason": "Paying Dave the plumber for the new boiler, he was here on Tuesday.",
                                     "amount": "310", "usual_amount": "180", "payee_age_days": "40", "on_a_call": "no"}})
def run(x, engine, body):
    p = {"amount": number(x.amount), "usual_amount": number(x.usual_amount) or 1.0, "payee_age_days": int(number(x.payee_age_days)), "hour": 14,
         "call_active": int(x.on_a_call.lower().startswith("y")), "device_new": 0}
    base = sim.tier(p, POLICY)
    body.fact("Risk score from the payment alone", "%d points, so %s" % (sim.risk_score(p), base))
    signs = re.search(PHRASES, x.reason, re.I)
    told = "A customer is about to pay $%s to a payee added %s days ago. They wrote: \"%s\"" % (x.amount, x.payee_age_days, x.reason)
    a = engine.ask(told + "\n\nAnswer each question from what they wrote. Answer false when it does not say.", {q: bool for q in STORY})
    worries = [text for q, text in STORY.items() if a[q]]
    body.fact("What the engine sees in the story", worries or "no sign of a scam")
    body.check("The engine did not wave through a known scam phrase", worries or not signs, signs.group(0) if signs else "none in the story")
    if body.failed:
        return body.hold("Payment paused", "The story contains a phrase scammers use. A person calls the customer.")
    final = max(base, "HOLD" if worries else "PASS", key=RANK.index)
    body.fact("Final decision", "payment says %s, story says %s, so %s" % (base, "HOLD" if worries else "PASS", final))
    if final == "PASS":
        return body.release("No warning sign, so the payment can go", "$%s. Neither the payment nor the story looks like a scam the app knows." % x.amount)
    m = engine.until(told + "\n\nWhat worries the bank: %s.\n\nWrite one or two short sentences to the customer that make them stop and check. Name the thing in their own story." % ("; ".join(worries) or "the size and timing of the payment"), {"message": str},
                     lambda m: body.check("The message is about their story", about(m["message"], x.reason), m["message"]))
    body.hold("Payment paused" if final == "HOLD" else "Warning shown before they can pay", ("A person calls the customer." if body.failed else m["message"]) + "\n\nWhy: " + ("; ".join(worries) or "the payment itself scores %s" % base))
