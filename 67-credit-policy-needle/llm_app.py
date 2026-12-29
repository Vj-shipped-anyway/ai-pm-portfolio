"""Credit Policy Navigator. The engine applies the policy to a case; the body makes sure it saw the exceptions."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, load, project

needle = project(__file__, "credit_policy_needle")
MANUAL = load(__file__, "example_manual.txt")
CLAUSES = {m.group(1): b.strip() for b in MANUAL.split("\n\n") for m in [re.match(r"([A-Z]?[\d.]+\d|[A-Z]\d*[-.]?\d+)\s", b.strip())] if m}


def condition(clauses, question):
    """Do the arithmetic: the clause with the exception, and whether the applicant's own figure meets it."""
    for k, c in clauses.items():
        m = re.search(r"(annual business revenue|verified annual income|[a-z]+ [a-z]+) of at least \$([\d,]+)", c)
        mine = m and re.search(re.escape(m.group(1)) + r" of \$([\d,]+)", question, re.I)
        if m:
            return k, None if not mine else float(mine.group(1).replace(",", "")) >= float(m.group(2).replace(",", ""))
    return None, False


def related(question):
    """The clauses that name the product, plus every clause that refers to one of them. Exceptions hide in the second group."""
    names = set(re.findall(r"[A-Z][a-z]+", question)) - {"What", "The", "How", "Can", "Is"}
    hits = {k for k, c in CLAUSES.items() if names and names <= set(re.findall(r"[A-Z][a-z]+", c))}
    hits |= {k for k, c in CLAUSES.items() if any(re.search(r"\bclause %s\b(?!\.\d)" % re.escape(h), c) for h in hits)}
    return {k: CLAUSES[k] for k in CLAUSES if k in hits}


@app(__file__, emoji="📖", name="Credit Policy Navigator", group="Lending",
     line="Answers a policy question for one applicant, including the exception buried in another section",
     engine_does="Reads the clauses together, picks the limit that applies and explains why",
     body_does="Follows every cross-reference, compares the applicant's figure with the exception itself, and checks the limit comes from the right clause",
     system="You apply a bank's credit policy to one applicant at a time. An exception replaces the general limit only when the applicant meets its condition.",
     inputs={"question": "Question about one applicant"},
     samples={"The exception applies": {"question": "What is the maximum loan term for Quill Business Line for an applicant with annual business revenue of $200,000?"},
              "The exception does not apply": {"question": "What is the minimum credit score for Juniper Personal Loan for an applicant with verified annual income of $45,000?"}})
def run(x, engine, body):
    found = related(x.question)
    if not found:
        return body.hold("No clause names this product", "Ask with the product's name as the manual writes it, for example Iris Credit Card.")
    body.fact("%d clauses that name the product or change it" % len(found), list(found.values()))

    where, meets = condition(found, x.question)
    if meets is None:
        return body.hold("One figure is missing", "Clause %s has an exception. Say what the applicant earns, in the words of the clause." % where)
    if where:
        body.fact("The exception in clause %s" % where, "the applicant %s it" % ("meets" if meets else "does not meet"))

    def test(a):
        clause = CLAUSES.get(a["clause"], "")
        body.check("The clause exists", bool(clause), a["clause"])
        if where and "except that" in clause:  # the limit and its exception share one clause
            clause = clause.split("except that")[1 if meets else 0]
        body.check("The limit is printed in that clause", re.fullmatch(r"\$?\d[\d,.]*%?( \w+)?", a["limit"].strip()) and a["limit"].strip() in clause, a["limit"])
        if where:
            body.check("The engine compared the figures correctly", a["meets_the_exception"] == meets, "it said %s" % ("met" if a["meets_the_exception"] else "not met"))
            body.check("The clause is the one that applies", (a["clause"] == where) == meets or "except that" in CLAUSES[where], a["clause"])

    a = engine.until("Policy clauses:\n%s\n\nQuestion: %s\n\nFirst compare the applicant's figure with the condition, using the numbers. "
                     "Then give the limit that applies, only the figure and its unit such as 12 months, and the clause number it comes from."
                     % ("\n\n".join(found.values()), x.question),
                     {"comparison": str, "meets_the_exception": bool, "limit": str, "clause": str}, test)
    body.finish("%s applies (clause %s)" % (a["limit"], a["clause"]), a["comparison"], held="Ask the policy desk")
