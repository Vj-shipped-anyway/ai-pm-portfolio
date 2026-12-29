"""Returned Payment Investigator. The engine works a returned payment with tools; the body decides what it may propose."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import Refused, app, load, rows

sys.path.insert(0, str(Path(__file__).parent / "src"))
from agentkit import matching  # noqa: E402  the project's own matching rules

CASES = {r["case_id"]: r for r in rows(load(__file__, "cases.csv"))}
PAYMENTS = {r["payment_id"]: r for r in rows(load(__file__, "payments.csv"))}
CODES = {r["code"]: r for r in rows(load(__file__, "reason_codes.csv"))}
WATCH = [r["name"] for r in rows(load(__file__, "parties_watchlist.csv"))]


@app(__file__, emoji="🧭", name="Returned Payment Investigator", group="Payments and treasury",
     line="Finds out why a payment bounced and proposes the fix, with a person holding the send button",
     engine_does="Decides what to look at next and writes the case note",
     body_does="Serves the records, checks account digits, names and the watchlist, and never lets the agent send money",
     system="You investigate returned payments for a bank. Look at the payment, the return reason, and the beneficiary before you propose anything. Use one tool at a time.",
     inputs={"case_id": "Case (C-0001 to C-0009, or others in the sample data)"},
     samples={"Two digits swapped in the account": {"case_id": "C-0001"}, "The account is closed": {"case_id": "C-0004"}})
def run(x, engine, body):
    case = CASES.get(x.case_id.strip().upper())
    if not case:
        return body.hold("Unknown case", x.case_id)
    pay, seen = PAYMENTS[case["payment_id"]], []

    def look_at_payment():
        """The payment as it was sent."""
        seen.append("payment")
        return {k: pay[k] for k in ("payment_id", "beneficiary_name", "beneficiary_account", "beneficiary_bank_code", "amount", "currency")}

    def read_return():
        """Why the other bank sent it back, and what they advise."""
        seen.append("return")
        code = CODES.get(case["reason_code"], {"description": "code not in our table"})
        return {"reason": code["description"], "name on return": case["returned_name"], "advised value": case["advised_value"] or "none given"}

    def screen_beneficiary():
        """Compare the names and check the watchlist."""
        seen.append("screen")
        kind, score = matching.classify_name_match(pay["beneficiary_name"], case["returned_name"])
        return "names: %s (%.2f). closest watchlist name: %.2f, %s" % (kind.lower(), score, near[0], "HIT" if near[0] >= matching.HIT_AT else "no hit")

    def finish(proposal, new_value, case_note):
        """Close the investigation. proposal is CORRECT_AND_RESEND or RETURN_TO_SENDER. new_value is the advised value to use, if any."""
        missing = {"payment", "return", "screen"} - set(seen)
        if missing:
            raise Refused("not yet. You have not used: " + ", ".join(sorted(missing)))
        if not case_note.strip():
            raise Refused("write the case note: why the payment came back and what you propose")

    near = max((matching.name_similarity(n, w), w) for n in (pay["beneficiary_name"], case["returned_name"]) for w in WATCH)
    done = engine.act("Case %s: payment %s of %s %s came back." % (case["case_id"], case["payment_id"], case["amount"], case["currency"]),
                      {"look_at_payment": (look_at_payment, {}), "read_return": (read_return, {}), "screen_beneficiary": (screen_beneficiary, {}),
                       "finish": (finish, {"proposal": str, "new_value": str, "case_note": str})}, steps=8)
    if not body.check("The investigation was finished", done is not None):
        return body.hold("A payments analyst takes the case")
    if not body.check("No watchlist hit", near[0] < matching.HIT_AT, "closest watchlist name %.2f" % near[0]):
        return body.hold("Stopped. The sanctions team looks at this first", done["case_note"])
    fixable = bool(case["advised_value"]) and CODES.get(case["reason_code"], {}).get("field_to_correct")
    if "RETURN" in done["proposal"].upper():
        body.check("Nothing usable was advised, so returning is right", not fixable, "the other bank advised %s" % case["advised_value"] if fixable else "")
        return body.finish("Ready to go back to the sender", done["case_note"], held="A payments analyst takes the case")
    body.check("The new value is the one the other bank advised", fixable and done["new_value"].strip() == case["advised_value"], done["new_value"])
    if fixable == "beneficiary_account":
        body.check("The new account number passes its check digit", matching.luhn_ok(done["new_value"].strip()), done["new_value"])
    if body.failed:
        return body.hold("A payments analyst takes the case")
    body.hold("Fix proposed, waiting for approval to send", "New %s: %s\n%s" % (fixable.replace("_", " "), case["advised_value"], done["case_note"]))
