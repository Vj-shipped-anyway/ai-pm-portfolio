"""Scam Call Interrupter. The engine recognises the story; the body decides how hard to stop the payment."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import about, app, number, project

sim = project(__file__, "scam_friction_sim")
POLICY = sim.policy_score(hold_score=6, warn_score=3)
KINDS = ("bank impersonation", "tech support", "romance", "investment", "invoice change", "family emergency", "no scam pattern")
RANK = ["PASS", "WARN", "HOLD"]


@app(__file__, emoji="📵", name="Scam Call Interrupter", group="Fraud and disputes",
     line="Steps in when a customer is being talked into a payment, with a question that breaks the spell",
     engine_does="Spots the scam story in what the customer typed and writes the one question to ask",
     body_does="Scores the payment itself. The engine can add friction but can never take it away",
     system="You protect bank customers from scams. You are kind and short, and you never blame the customer.",
     inputs={"reason": "What the customer says the payment is for", "amount": "Amount in dollars", "usual_amount": "Their usual payment in dollars",
             "payee_age_days": "Days since the payee was added", "on_a_call": "On a phone call now? (yes or no)"},
     samples={"Moving money to a \"safe account\"": {"reason": "The bank's fraud team called me. They said my account is under attack and I must move my savings to a safe account right now.",
                                                    "amount": "4800", "usual_amount": "150", "payee_age_days": "0", "on_a_call": "yes"},
              "Paying the plumber": {"reason": "Paying Dave the plumber for the new boiler, he was here on Tuesday.",
                                     "amount": "310", "usual_amount": "180", "payee_age_days": "40", "on_a_call": "no"}})
def run(x, engine, body):
    p = {"amount": number(x.amount), "usual_amount": number(x.usual_amount), "payee_age_days": int(number(x.payee_age_days)), "hour": 14,
         "call_active": int(x.on_a_call.lower().startswith("y")), "device_new": 0}
    base = sim.tier(p, POLICY)
    body.fact("Risk score from the payment alone", "%d points, so %s" % (sim.risk_score(p), base))
    a = engine.ask("The customer is about to pay $%s to a payee added %s days ago. They wrote: \"%s\"\n\nWhich scam pattern fits, if any? Then write one short question "
                   "or sentence that helps them stop and check, naming the thing in their story that worries you. If no pattern fits, write a normal confirmation."
                   % (x.amount, x.payee_age_days, x.reason), {"pattern": KINDS, "why": str, "message": str})
    final = max(base, "PASS" if a["pattern"] == "no scam pattern" else "HOLD", key=RANK.index)
    signs = re.search(r"safe account|gift card|crypto|bitcoin|keep (it|this) secret|don.t tell|police|tax office|remote|bank (told|called|said)|never met|guarantee|urgent", x.reason, re.I)
    body.check("The engine did not wave through a known scam phrase", not signs or a["pattern"] != "no scam pattern", signs.group(0) if signs else "none in the story")
    if body.failed:
        return body.hold("Payment paused", "The story contains a phrase scammers use. A person calls the customer.")
    body.fact("Final decision", "payment says %s, story says %s, so %s" % (base, a["pattern"], final))
    if final == "PASS":
        return body.release("Payment goes ahead", a["message"] if about(a["message"], x.reason, x.amount, "payment confirm") else "Your payment of $%s is on its way." % x.amount)
    body.hold("Payment paused" if final == "HOLD" else "Warning shown before they can pay", a["message"] + "\n\nWhy: " + a["why"])
