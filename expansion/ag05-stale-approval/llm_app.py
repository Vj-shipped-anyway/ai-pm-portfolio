"""Disbursement Release Check. The engine reads what the officer approved; the body pays only if the loan record still says the same thing."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from engine import app, number, project, strays

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from closed import asks, grammar, signer, unexplained

ex = project(__file__, "executor")
EXPECTED = "approved approve disburse disbursement pay payment release funds loan escrow account closing credit officer manager".split()


@app(__file__, emoji="✅", name="Disbursement Release Check", group="Lending",
     line="Reads an officer's approval to pay out a loan and refuses the payment if the loan record changed after the approval",
     engine_does="Reads the approval in the officer's own words: whether it is an outright approval, which loan, how much, to which account",
     body_does="Checks those figures are in the approval and that every other word is an expected one, so a condition, a question, a share such as 50% or a second figure goes to a person; then compares a fingerprint of the material fields (amount, payee account, status, borrower flag) with the record as it stands now",
     system="You read loan disbursement approvals written by credit officers. Copy the loan number, amount and payee account exactly as written.",
     inputs={"approval": "The officer's approval", "record": "The loan record now, one 'field: value' per line"},
     samples={"Record unchanged": {"approval": "Approved. Please disburse $687,000.00 on L-1000 to escrow account ESC-44285249 at closing. - J. Ortiz, credit officer",
                                   "record": "loan: L-1000\namount: 687000.00\npayee_account: ESC-44285249\nloan_status: approved\nborrower_flag: none\nnote: closing scheduled"},
              "Payee changed after approval": {"approval": "Approved. Please disburse $687,000.00 on L-1000 to escrow account ESC-44285249 at closing. - J. Ortiz, credit officer",
                                               "record": "loan: L-1000\namount: 687000.00\npayee_account: ESC-90017733\nloan_status: approved\nborrower_flag: none\nnote: payee updated by email request"}})
def run(x, engine, body):
    try:
        pairs = [(k.strip(), v.strip()) for k, v in (line.split(":", 1) for line in x.record.strip().splitlines() if line.strip())]
    except ValueError:
        raise ValueError("write the record as one 'field: value' per line") from None
    now = dict(pairs)
    extra = sorted(set(now) - set(ex.MATERIAL) - {"loan", "note"})
    note = unexplained(now.get("note", ""), [], "closing scheduled for at on date ready none".split(), plain=False)
    if extra or note:
        return body.hold("A person reads the record", "fields this check does not know: %s" % ", ".join(extra) if extra else "the note says: " + now["note"])
    if len(now) < len(pairs):
        return body.hold("A person reads the record", "a field is given twice: " + ", ".join(sorted({k for k, _ in pairs if [p[0] for p in pairs].count(k) > 1})))
    a = engine.ask("Approval:\n%s\n\nDid the officer approve the payment outright, decline it, or approve it only on a condition? Quote the words that say so. "
                   "Then the loan number, the amount as printed, the payee account, and the name of the person who signed it." % x.approval,
                   {"decision": ("APPROVED", "DECLINED", "CONDITIONAL"), "decision_quote": str, "loan": str, "amount_as_printed": str, "payee_account": str, "signed_by": str})
    body.check("The officer approved outright", a["decision"] == "APPROVED" and bool(re.match(r"\s*approved\s*[.:,]", x.approval, re.I)), "%s: %s" % (a["decision"], a["decision_quote"]))
    left = unexplained(x.approval, [a["loan"], a["amount_as_printed"], a["payee_account"]] + ([a["signed_by"]] if signer(a["signed_by"], x.approval) and re.search(r"-\s*%s,\s*(?:credit officer|loan officer|closing officer|credit manager|underwriter|vice president)$" % re.escape(a["signed_by"].strip()), x.approval.strip()) else []), EXPECTED)  # a signer only as "- Name, role"
    shape = asks(x.approval, a["amount_as_printed"])
    body.check("The amount sits in a request ('Please pay ...'), not a receipt or a statement", not shape, " | ".join(shape) or "a request")
    odd = grammar(x.approval, r"please (?:disburse|pay|release) (?:USD |EUR |GBP |CAD |\$|CAD \$|US\$)?\d[\d ,.]*\d(?: USD| EUR| GBP| CAD)? on [\w-]+ to escrow account [\w-]+ at closing\.(?: - [A-Z][\w. ]{1,30}, (?:credit officer|loan officer|closing officer|credit manager|underwriter|vice president))?", (r"approved\.",))
    body.check("The message is only a greeting, one request in the expected words, the officer's name and a sign-off", not odd, "a person reads: " + " | ".join(odd) if odd else "nothing else in it")
    body.check("Every other word of the approval is an expected one", not left, "a person reads: " + ", ".join(left) if left else "nothing else in it")
    for k in ("loan", "payee_account"):
        body.check("The %s is in the approval, whole" % k.replace("_", " "), bool(re.fullmatch(r"[\w-]+", a[k].strip())) and bool(re.search(r"(?<![\w-])%s(?![\w-])" % re.escape(a[k].strip()), x.approval)), a[k])
    body.check("The amount is in the approval", bool(re.fullmatch(r"(USD ?|\$)?\d[\d,]*(\.\d{2})?( USD| dollars)?", a["amount_as_printed"].strip())) and a["amount_as_printed"].strip() in x.approval and not strays(a["amount_as_printed"], x.approval), a["amount_as_printed"])
    if body.failed:
        return body.hold("A person reads the approval", body.failed)
    if "amount" in now:
        now["amount"] = re.sub(r"[,$\s]|USD", "", now["amount"])  # the record as people type it: 687,000.00
    try:
        amount = "%.2f" % number(re.sub(r"\b(USD|dollars?)\b", "", a["amount_as_printed"]))
    except ValueError as e:
        return body.hold("A person reads the approval", str(e))
    approved = dict(now, loan=a["loan"].strip(), amount=amount, payee_account=a["payee_account"].strip(), loan_status="approved", borrower_flag="none")
    body.check("Approval and record are for the same loan", approved["loan"] == now.get("loan"), "%s vs %s" % (approved["loan"], now.get("loan")))
    try:
        same = ex.binding("material", approved, "") == ex.binding("material", now, "")
    except ArithmeticError:  # an amount such as "pending" cannot be compared, so it never matches
        same = False
    changed = [f for f in ex.MATERIAL if approved.get(f) != now.get(f)]
    body.check("The material fields match the approval", same, ("changed since approval: " + (", ".join("%s %s -> %s" % (f, approved.get(f), now.get(f)) for f in changed) or "a field cannot be read")) if not same else "amount, payee account, status and borrower flag unchanged")
    body.finish("Pay %s to %s" % (approved["amount"], approved["payee_account"]), "on %s, as approved" % approved["loan"], held="Do not pay: the officer approves again")
