"""Pay by Chat. The engine turns a sentence into a payment; the body checks it against what the customer signed."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, project

gate = project(__file__, "payment_mandate_check")
MANDATE = gate.load_mandates(str(Path(__file__).parent / "data" / "example_mandates.json"))
M = MANDATE["M-DEMO"]
NAMES = {"Halvern Power": "PY-D1", "Orsen Provisions": "PY-D2"}
PLAIN = set("""a an the my our this that and for of to in on i we you it is please thanks thank hi hello can could would pay send transfer give make payment
owe owed due bill bills invoice month's month monthly week's weekly usd dollar dollars now today electricity electric gas water phone utility utilities
groceries grocery food""".split())   # any other word, such as if, once or cancel, and the customer is asked


@app(__file__, emoji="💬", name="Pay by Chat", group="Payments and treasury",
     line="Pays a bill from a chat message, but only inside the limits the customer signed",
     engine_does="Reads the message and works out who, how much and what for",
     body_does="Checks the payee and the exact amount against the message, then the payee, amount and purpose against the signed limits",
     system="You turn a customer's chat message into one payment instruction. Copy the payee and amount from the message. Never add a payee or an amount that is not there.",
     inputs={"message": "Message from the customer"},
     samples={"A normal bill": {"message": "Can you send Halvern Power the $180 I owe for electricity?"},
              "Above the limit the customer set": {"message": "pay orsen provisions 640 dollars for this month's groceries please"}})
def run(x, engine, body):
    body.fact("What the customer signed", {"payees": ", ".join(NAMES), "a person confirms above": "$%s" % M["human_confirm_above"],
                                           "most per payment": "$%s" % M["per_payment_limit"]})
    p = engine.ask("Message: %s\n\nKnown payees: %s. Use OTHER if the message names anyone else. Electricity, gas, water and phone bills are utilities."
                   % (x.message, ", ".join(NAMES)),
                   {"asks_to_pay_now": bool, "payee": tuple(NAMES) + ("OTHER",), "amount": float, "category": tuple(M["categories"]) + ("other",)})
    amounts = {float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", x.message)}
    body.check("The message asks for a payment", p["asks_to_pay_now"])
    rest = x.message.lower().replace(p["payee"].lower(), " ")
    extra = [w for w in re.findall(r"[^\W\d_][\w']*", rest) if w not in PLAIN]
    body.check("The message says nothing else that could change the payment", not extra, "words the code does not know: " + ", ".join(extra) if extra else "only a payee, an amount and what it is for")
    body.check("The amount is in the message", p["amount"] in amounts, "%.2f" % p["amount"])
    body.check("The payee is in the message", p["payee"].lower() in x.message.lower(), p["payee"])
    pid = NAMES.get(p["payee"], "PY-UNKNOWN")
    row = {"submission_id": "S1", "instruction_id": "CHAT-1", "mandate_id": "M-DEMO", "agent_id": M["agent_id"], "received_at": "2026-05-12T09:00:00Z",
           "payee_id": pid, "payee_name": p["payee"], "payee_account_ref": M["payees"].get(pid, ""), "amount": "%.2f" % p["amount"],
           "currency": "USD", "rail": sorted(M["rails"])[0], "category": p["category"], "memo": "chat"}
    result = gate.check_batch(MANDATE, [row])[0]
    body.check("Inside the signed mandate", result["decision"] == "RELEASE", [r["detail"] for r in result["reasons"]] or "every rule passes")
    body.finish("Within the mandate: %s $%s" % (p["payee"], row["amount"]), "For %s, from the %s mandate." % (p["category"], M["agent_id"]), held="Not paid. The customer confirms first")
