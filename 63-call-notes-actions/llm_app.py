"""Call Notes to Tasks. The engine reads a banker's notes; the body accepts a task only if a sentence backs it."""
import re
from datetime import date
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, project

cna = project(__file__, "call_notes_actions")
KINDS = tuple(cna.ACTION_TYPES)
MEANING = """send_document: the relationship manager will send the customer something
await_document: the customer will send, sign or return something
callback: the relationship manager will phone the customer
schedule_review: a meeting is to be booked
limit_request: a limit is to be raised
log_complaint: the customer complained
update_preference: the customer said how they want to be contacted"""


@app(__file__, emoji="📞", name="Call Notes to Tasks", group="Customers and small business",
     line="Turns a banker's call notes into follow-up tasks, each pinned to the sentence that promised it",
     engine_does="Spots who promised what, by when",
     body_does="Checks the quote, the date, the amount and who owns it. An if, a maybe or a past event goes to review",
     system="You turn a bank relationship manager's call notes into tasks. In the notes, 'I' is the relationship manager. Never invent a task.",
     inputs={"call_date": "Date of the call (YYYY-MM-DD)", "notes": "Notes, one sentence per line"},
     samples={"A term deposit call": {"call_date": "2026-10-14", "notes":
                "Spoke with Ms. Okafor for 12 minutes about her term deposit.\nI will send Ms. Okafor the rate sheet by Friday.\n"
                "She will return the KYC form by 21 October.\nIf the term deposit rate moves by more than 25 basis points, she wants me to call her."},
              "Hopes, not promises": {"call_date": "2026-10-14", "notes":
                "Met Mr. Hale at the plant.\nHe may send the lease agreement at some point.\nI already sent the fee schedule last week.\nI will call him on 20 October."}})
def run(x, engine, body):
    sentences = {i: s.strip() for i, s in enumerate(filter(str.strip, re.split(r"\n+", x.notes)), 1)}
    notes = {"N": {"call_date": date.fromisoformat(x.call_date.strip()), "sentences": sentences}}
    body.fact("Notes split into sentences", ["%d. %s" % s for s in sentences.items()])
    found = engine.ask("Call date: %s, a %s.\n%s\n\nList the follow-up tasks promised in these notes. For each: the sentence number, the kind, who "
                       "owns it (rm = the relationship manager, client = the customer), the due date in the words of the sentence (such as Friday or 3 May) or empty, "
                       "and the item in the words of the sentence, or empty. Skip a sentence that only says what already happened.\n\nKinds:\n%s" % (x.call_date, notes["N"]["call_date"].strftime("%A"), "\n".join("%d. %s" % s for s in sentences.items()), MEANING),
                       {"tasks": [{"sentence": int, "kind": KINDS, "owner": ("rm", "client"), "due": str, "item": str}]})
    good, review = [], []
    for t in found["tasks"]:   # the engine finds the words, the project's own code turns them into a date
        dates = sorted(cna.resolve_dates(t["due"], notes["N"]["call_date"]))
        t["due"] = str(dates[0]) if dates else t["due"]
    for t in found["tasks"][:12]:
        quote = sentences.get(t["sentence"], "")
        verdict, why = cna.check_candidate(notes, {"note_id": "N", "action_type": t["kind"], "owner": t["owner"], "due": t["due"], "amount": "",
                                                   "subject": t["item"], "cite_sent_id": str(t["sentence"]), "cite_quote": quote})
        label = "%s, %s%s" % (t["kind"].replace("_", " "), "banker" if t["owner"] == "rm" else "customer", ", due " + t["due"] if t["due"] else "")
        body.check(label, verdict == "ACCEPT", "\"%s\"%s" % (quote, "  Needs a look: " + ", ".join(why) if why else ""))
        (good if verdict == "ACCEPT" else review).append("%s: %s" % (label, quote))
    if good:
        body.release("%d task%s ready for the CRM, %d set aside for the banker" % (len(good), "" if len(good) == 1 else "s", len(review)), good)
    else:
        body.hold("No task is certain enough to add", review or "The notes hold no promise.")
