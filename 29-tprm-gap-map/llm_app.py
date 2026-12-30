"""AI Contract Gap Finder. The engine looks for the five terms AI vendors leave out; the body checks each clause it claims to find."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, cite

TERMS = {"notice_of_model_change": "The vendor must tell you before it changes the AI model", "no_training_on_your_data": "The vendor may not train its models on your data",
         "deletion_of_your_data": "The vendor deletes your data after a stated time", "names_the_model_supplier": "The vendor names the company whose AI model it uses", "right_to_audit": "You may audit or see independent test reports"}
ABOUT = {"notice_of_model_change": r"notice|notif", "no_training_on_your_data": r"train|improve", "deletion_of_your_data": r"delet|destroy|\bdays\b",
         "names_the_model_supplier": r"suppl|subprocessor|provided by", "right_to_audit": r"audit|report"}   # a word the clause cannot do without
AGAINST = {"notice_of_model_change": r"without (any |prior )?notice|no (notice|obligation|duty)|not (be )?(required|obliged)|discretion", "no_training_on_your_data": r"^(?!.*\b(not|never|no)\b)|\bnot (be )?(restrict|prevent|limit|prohibit)|any purpose|not only", "deletion_of_your_data": r"(not|never|no)\b[^.]*(delet|destroy)|(delet|destroy)[^.]*\b(never|not)\b|reasonable period|indefinite|discretion|any number of",
           "names_the_model_supplier": r"(not|no)\b[^.]*(disclos|name|list)", "right_to_audit": r"\b(no|not|never|waive)\b"}   # the clause is on the subject but says the opposite
GOOD = """4.1 Supplier shall give Customer at least 60 days written notice before replacing or upgrading any machine learning model used in the Service.
4.2 Supplier shall not use Customer Data to train or improve any model.
4.3 Customer Data is deleted within 30 days of the end of this Agreement.
7.2 The Service uses models supplied by Northlake AI Inc. Supplier shall list any other subprocessor in Schedule C.
11.1 Customer may audit Supplier's controls once a year on 20 days notice."""
POOR = """4.1 Supplier may improve the Service from time to time, including its underlying technology.
4.2 Supplier may use de-identified Customer Data to develop and improve its products.
9.3 On termination Supplier will return or destroy Confidential Information within a reasonable period.
11.1 Supplier will provide its latest independent control report on request."""


@app(__file__, emoji="📑", name="AI Contract Gap Finder", group="Governance and audit",
     line="Checks an AI vendor's contract for the five clauses that standard contracts leave out",
     engine_does="Finds the clause for each term and drafts wording where it is missing or weak",
     body_does="Looks up the clause behind every pick, rejects one that is about something else, and counts the gaps",
     system="You review contracts with AI vendors for a bank. PRESENT means the clause clearly protects the bank. WEAK means a clause touches the topic but favours the vendor or is vague. MISSING means no clause. A different clause settles each term. Draft one plain sentence for every WEAK or MISSING term. This is not legal advice.",
     inputs={"contract": "Contract text"},
     samples={"Written for the vendor": {"contract": POOR}, "Written for the bank": {"contract": GOOD}})
def run(x, engine, body):
    clauses = [c.strip() for c in re.split(r"\n+", x.contract) if c.strip()]
    numbered = "\n".join("[%d] %s" % c for c in enumerate(clauses, 1))

    def test(a):
        for t, v in a.items():
            v["term"], v["quote"] = t, clauses[v["clause"] - 1] if v["status"] != "MISSING" and 1 <= v["clause"] <= len(clauses) else ""
            if v["status"] != "MISSING":
                body.check("The clause exists: " + TERMS[t], v["quote"], "[%d] %s" % (v["clause"], v["quote"]))
            if v["status"] == "PRESENT":
                body.check("The clause does not say the opposite: " + TERMS[t], not re.search(AGAINST[t], v["quote"], re.I | re.S), v["quote"])
                body.check("The clause is about it: " + TERMS[t], re.search(ABOUT[t], v["quote"], re.I), v["quote"])
            else:
                body.check("There is wording to ask for: " + TERMS[t], len(v["proposed_wording"].split()) >= 5, v["proposed_wording"])
                body.check("The contract does not already say it: " + TERMS[t], not cite(" ".join(v["proposed_wording"].split()[:8]), x.contract), "this wording is already in the contract, so the term is PRESENT")
        used = [v["clause"] for v in a.values() if v["status"] == "PRESENT"]
        body.check("No clause is used to prove two terms", len(set(used)) == len(used), used)

    a = engine.until("Contract, one clause per line:\n%s\n\nTerms:\n%s\n\nFor each term, give the number in square brackets of the clause that comes closest, or 0 if no clause touches it."
                     % (numbered, "\n".join("%s: %s" % t for t in TERMS.items())),
                     {t: {"clause": int, "status": ("PRESENT", "WEAK", "MISSING"), "proposed_wording": str} for t in TERMS}, test)
    if body.failed:
        return body.hold("Read the contract by hand", body.failed)
    a = list(a.values())
    gaps = [t for t in a if t["status"] != "PRESENT"]
    body.fact("Terms", ["%s: %s" % (TERMS[t["term"]], t["status"].lower()) for t in a])
    if gaps:
        return body.hold("%d of %d terms to negotiate" % (len(gaps), len(TERMS)), ["%s: ask for \"%s\"" % (TERMS[t["term"]], t["proposed_wording"]) for t in gaps])
    body.release("All five clauses found. A lawyer still reads them", ["%s: %s" % (TERMS[t["term"]], t["quote"]) for t in a])
