"""Second Reader. The engine reads a customer file without seeing the first answer; the body compares the two and routes the case."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, cite, project

ops = project(__file__, "step_04_with_oversightops")
CLEAN = """Customer: Ana Whitcombe, 41, dental hygienist. Opening a savings account.
Passport valid to 2031, checked against the chip. Address proved with a water bill dated last month.
Source of funds: salary from Whitcombe Dental Group, about 4,100 a month, payslips attached.
No adverse media. Expected use: salary in, rent out."""
ODD = """Customer: Marlow Trading LLC, formed 5 weeks ago. Opening an operating account.
Two directors, both appointed on the same day. Ownership chart shows a holding company in a country on our high-risk list, owner not named.
Source of funds: "investment proceeds", no document attached.
Expected use: incoming wires of 200,000 to 400,000 a month. Stated business: event furniture rental, no website, no staff."""


@app(__file__, emoji="👓", name="Second Reader", group="Customers and small business",
     line="Reads a new customer's file before seeing the first decision, so a rubber stamp gets caught",
     engine_does="Reads the file cold and gives its own decision with the sentences behind it",
     body_does="Compares it with the first decision, then routes the case by customer type and risk",
     system="You are the second reviewer of new bank customers. APPROVE when identity, ownership and source of funds are all proved. EDD_REQUIRED when any of the three is missing or odd. REJECT only for proven fraud. Quote the file.",
     inputs={"file": "Customer file", "first_decision": "First decision (APPROVE, EDD_REQUIRED or REJECT)", "customer_tier": "Customer type (retail, sme or private_banking)", "country_risk": "Country risk (1 low to 4 high)"},
     samples={"A company with a hidden owner": {"file": ODD, "first_decision": "APPROVE", "customer_tier": "sme", "country_risk": "3"},
              "A simple savings account": {"file": CLEAN, "first_decision": "APPROVE", "customer_tier": "retail", "country_risk": "1"}})
def run(x, engine, body):
    a = engine.until("Customer file:\n%s" % x.file,
                     {"decision": ("APPROVE", "EDD_REQUIRED", "REJECT"), "difficulty_1_to_5": int, "evidence": [str], "what_is_missing": str},
                     lambda a: [body.check("It quotes the file", bool(a["evidence"]))] + [body.check("Quote is in the file", cite(q, x.file), q) for q in a["evidence"]])
    hard = min(5, max(1, a["difficulty_1_to_5"]))
    queue = ops.difficulty_route({"difficulty_score": hard, "ai_confidence": 0.5 if hard >= 4 else 0.9, "customer_tier": x.customer_tier, "country_risk_tier": x.country_risk})
    body.fact("Queue for this case", "%s reviewer" % queue)
    first = x.first_decision.strip().upper()
    body.check("Both readers agree", a["decision"] == first, "first %s, second %s" % (first, a["decision"]))
    body.check("The case may close without a lead reviewer", queue != "lead", "customer type %s, country risk %s" % (x.customer_tier, x.country_risk))
    flag = re.search(r"(owner|control|shareholder)[^.]{0,60}(not (named|disclosed|known|given)|unnamed|undisclosed|declin|refus|unknown)|nominee|bearer share|(not|no) [^.]{0,30}(source of funds|proof of address)", x.file, re.I)
    body.check("The file has no red flag that code can see", not flag, flag.group(0) if flag else "none")
    body.finish("Agreed: " + first, a["evidence"], held="A %s reviewer decides" % queue)
