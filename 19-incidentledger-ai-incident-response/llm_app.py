"""AI Incident Triage. The engine reads the incident report; the body sets the severity and starts the notification clocks."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, cite, load, project, rows

ledger = project(__file__, "step_04_with_incidentledger")
CLOCKS = rows(load(__file__, "policy.csv"))
KIND = {"personal_data_exposed": bool, "loan_or_credit_decision_involved": bool}


@app(__file__, emoji="🚑", name="AI Incident Triage", group="Agents and tools",
     line="Reads a messy incident report, sets the severity by rule and tells you which clocks just started",
     engine_does="Pulls out the facts that decide severity and says what kind of failure it is",
     body_does="Applies the severity rubric, so a calm tone cannot lower it, catches a missed customer count or data leak, and works out who must be told and when",
     system="You triage incidents in AI systems at a bank. Take facts only from the report. customers_affected is the largest number of customers the report states, 0 if none is given. financial_impact is none, low, medium or high; use none when the report does not mention money. duration_hours is 0 if not given, and one day is 24. failure is security_injection only when an outsider tricked the system. first_action is one plain sentence saying what to do next.",
     inputs={"report": "Incident report"},
     samples={"Calm words, serious facts": {"report": "Minor wording issue spotted in the mortgage prescreen assistant. For about 9 days the decline letters gave a reason that was not the real one. 898 applicants received one. Nothing leaked. We have corrected the template and will review next sprint."},
              "Loud words, small problem": {"report": "URGENT!!! The internal meeting notes assistant is completely broken! It spelled a colleague's name wrong in 3 summaries this morning. Very embarrassing. No customers involved."}})
def run(x, engine, body):
    plain = x.report.replace(",", "")
    numbers = {int(n) for n in re.findall(r"\b\d+\b", plain)}
    counts = [int(n) for n in re.findall(r"\b(\d+) (?:\w+ )?(?:customers|applicants|borrowers|accounts|people|cardholders)\b", plain, re.I)]
    leak = re.search(r"(?<!nothing )(?<!not )(?<!no )(?<!never )\b(leaked|exposed|account numbers?|social security|passwords?|data breach)\b", plain, re.I)

    def test(a):
        body.check("The key sentence is in the report", cite(a["key_sentence"], x.report), a["key_sentence"])
        body.check("The customer count is in the report", a["customers_affected"] == max(counts, default=0) or a["customers_affected"] in numbers, a["customers_affected"])
        body.check("No larger count of customers was missed", a["customers_affected"] >= max(counts, default=0), max(counts, default=0))
        body.check("Words about a data leak were not missed", a["personal_data_exposed"] or not leak, leak and leak.group(0))
    a = engine.until("Report:\n" + x.report, dict(KIND, customers_affected=int, financial_impact=("none", "low", "medium", "high"), duration_hours=int, failure=tuple(ledger.CATEGORIES), key_sentence=str, first_action=str), test)
    days = [24 * int(n) for n in re.findall(r"\b(\d+) days?\b", plain, re.I)] + [int(n) for n in re.findall(r"\b(\d+) hours?\b", plain, re.I)]
    if max(days, default=0) > a["duration_hours"]:
        body.fact("Duration taken from the report's own words", "%d hours, the engine read %d" % (max(days), a["duration_hours"]))
        a["duration_hours"] = max(days)
    sure = any(w in x.report.lower() for w in ledger.KEYWORDS[a["failure"]])
    inc = {"customers_affected": a["customers_affected"], "financial_impact_band": a["financial_impact"], "duration_hours": a["duration_hours"],
           "pii_exposed": a["personal_data_exposed"], "regulated_decision_involved": a["loan_or_credit_decision_involved"]}
    sev, why = ledger.rubric(inc)
    body.fact("Severity %s" % sev, why)
    flags = ledger.policy_flags(inc, sev)
    clocks = ["%s within %s hours (assumed for a modelled bank, confirm with counsel)" % (c["clock_name"], c["hours"]) for c in CLOCKS if flags.get(c["applies_to"])]
    text = ["First: " + a["first_action"], "Failure type: " + (a["failure"].replace("_", " ") if sure else "for a person to set. The engine guessed %s, and nothing in the report says so" % a["failure"].replace("_", " "))] + clocks
    if body.failed:
        return body.hold("Read the report again")
    if clocks:
        return body.hold("%s. The incident lead confirms, %d clocks running" % (sev, len(clocks)), text)
    body.release("%s. Handle it in the normal queue" % sev, text)
