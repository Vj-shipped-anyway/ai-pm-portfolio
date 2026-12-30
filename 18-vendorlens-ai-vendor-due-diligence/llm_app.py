"""Vendor Evidence Reader. The vendor says yes to everything; the engine reads the documents and the body counts only proved yeses."""
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, cite, load, rows

QUESTIONS = {q["question_id"]: q["text"] for q in rows(load(__file__, "questions.csv"))}
ASKED = ("Q02", "Q04", "Q07", "Q10", "Q13", "Q15")
STRONG = """Independent control report, May 2026. We tested encryption of data at rest and in transit and noted no exceptions. The incident response plan was exercised in March 2026 with a written after-action report.
Penetration test summary, April 2026. External testers completed the yearly test. Scope included attempts to inject instructions through uploaded documents; two findings were fixed and retested.
Model document. Accuracy was tested on 4,000 labelled claims. No testing by customer group has been performed.
Contract, clause 9. Supplier shall give 30 days written notice before changing the model version."""
WEAK = """Marketing brochure. Our platform is secure by design and trusted by leading banks. We take privacy seriously.
Contract, clause 9. Supplier may update the service, including underlying models, at any time without notice.
Penetration test summary, June 2023. External testers completed the yearly test."""

MONTHS = "jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec"


@app(__file__, emoji="🔎", name="Vendor Evidence Reader", group="Governance and audit",
     line="Your AI vendor answered yes to everything: finds which answers its own documents support",
     engine_does="Hunts through the documents for the sentence that proves or contradicts each answer",
     body_does="Counts only a yes with a real quote, and ignores proof older than two years",
     system="You check a vendor's questionnaire against its documents. PROVED needs a sentence that shows the thing was done or is promised in the contract. CONTRADICTED needs a sentence that says otherwise. Marketing language proves nothing. If no sentence speaks to the question, answer NOT_SHOWN and leave the quote empty.",
     inputs={"documents": "The vendor's documents", "today": "Date of this review (YYYY-MM-DD)"},
     samples={"Good papers, two gaps": {"documents": STRONG, "today": "2026-12-01"}, "Mostly brochure": {"documents": WEAK, "today": "2026-12-01"}})
def run(x, engine, body):
    now = date.fromisoformat(x.today.strip())
    a = engine.ask("The vendor answered yes to all of these:\n%s\n\nDocuments:\n%s" % ("\n".join("%s %s" % (q, QUESTIONS[q]) for q in ASKED), x.documents),
                   {"answers": [{"question": ASKED, "finding": ("PROVED", "CONTRADICTED", "NOT_SHOWN"), "quote": str}]})
    found = {i["question"]: i for i in a["answers"]}
    good = 0
    for q in ASKED:
        i = found.get(q, {"finding": "NOT_SHOWN", "quote": ""})
        why = i["quote"] or "nothing in the documents"
        ok = i["finding"] == "PROVED"
        if ok and not cite(i["quote"], x.documents):
            ok, why = False, "the quote is not in the documents: " + why
        elif ok:
            line = next((l for l in x.documents.splitlines() if cite(i["quote"], l) or cite(l, i["quote"])), "")
            when = re.search(r"(?:\b(%s)[a-z]*\.? )?\b(20\d\d)\b" % MONTHS, line, re.I)
            months = when and 12 * (now.year - int(when.group(2))) + now.month - (MONTHS.split("|").index(when.group(1).lower()) + 1 if when.group(1) else 1)
            if when and months > 24:
                ok, why = False, "older than two years: " + why
        good += ok
        body.check("%s %s" % (q, QUESTIONS[q]), ok, why if ok or i["finding"] != "CONTRADICTED" else "contradicted: " + why)
    body.finish("All %d answers are proved" % good, "The vendor's documents support every yes.", held="%d of %d answers are proved. Ask the vendor for the rest" % (good, len(ASKED)))
