"""Credit Policy Navigator. The engine applies the policy to a case; the body makes sure it saw the exceptions."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, load, number, project, strays

needle = project(__file__, "credit_policy_needle")
MANUAL = load(__file__, "example_manual.txt")
CLAUSES = {m.group(1): b.strip() for b in MANUAL.split("\n\n") for m in [re.match(r"([A-Z]?[\d.]+\d|[A-Z]\d*[-.]?\d+)\s", b.strip())] if m}


def condition(clauses):
    """The clause that holds an exception, what it measures and the least the applicant needs."""
    for k, c in clauses.items():
        m = re.search(r"(annual business revenue|verified annual income|[a-z]+ [a-z]+) of at least \$([\d,]+)", c)
        if m:
            return k, m.group(1), number(m.group(2))
    return None, "", 0


def related(question):
    """The clauses that name the product, plus every clause that refers to one of them. Exceptions hide in the second group."""
    known = set(re.findall(r"[A-Z][a-z]+", " ".join(re.findall(r"(?:[A-Z][a-z]+ ){1,3}[A-Z][a-z]+", MANUAL))))   # words used inside product names
    names = set(re.findall(r"[A-Z][a-z]+", question)) & known - {"What", "The", "How", "Can", "Is", "A", "We", "They", "Someone"}
    hits = {k for k, c in CLAUSES.items() if names and names <= set(re.findall(r"[A-Z][a-z]+", c))}
    hits |= {k for k, c in CLAUSES.items() if any(re.search(r"\bclause %s\b(?!\.\d)" % re.escape(h), c) for h in hits)}
    return {k: CLAUSES[k] for k in CLAUSES if k in hits}


@app(__file__, emoji="📖", name="Credit Policy Navigator", group="Lending",
     line="Ask in your own words what one applicant can get. It finds the exception buried in another section",
     engine_does="Turns loose wording into the figure the policy asks for, reads the clauses together and picks the limit that applies",
     body_does="Follows every cross-reference, does the comparison again itself, and checks the limit comes from the right clause",
     system="You apply a bank's credit policy to one applicant at a time. An exception replaces the general limit only when the applicant meets its condition.",
     inputs={"question": "Question about one applicant"},
     samples={"The exception applies": {"question": "A florist who turns over about $200,000 a year wants to pay off a Quill Business Line as slowly as we allow. How many months can we give?"},
              "The exception does not apply": {"question": "Someone on $45,000 a year, payslips checked, asks for a Juniper Personal Loan. How low can the credit score be?"}})
def run(x, engine, body):
    found = related(x.question)
    if not found:
        return body.hold("No clause names this product", "Ask with the product's name as the manual writes it, for example Iris Credit Card.")
    body.fact("%d clauses that name the product or change it" % len(found), list(found.values()))

    where, measure, least = condition(found)
    if where:
        body.fact("Clause %s holds an exception" % where, "%s of at least $%s" % (measure, format(least, ",.0f")))
    if where and not re.search(r"\$ ?\d", x.question):
        return body.hold("One figure is missing", "Clause %s has an exception. Say what the applicant's %s is." % (where, measure))

    def test(a):
        clause = CLAUSES.get(a["clause"], "")
        body.check("The clause exists", bool(clause), a["clause"])
        figure = re.sub(r"[^\d.]", "", a["applicant_figure"])
        figure = figure if re.fullmatch(r"\d+(\.\d+)?", figure) else ""
        meets = bool(where and figure) and float(figure) >= least
        if where:
            body.check("The applicant's figure is in the question", figure and not strays(a["applicant_figure"], x.question), a["applicant_figure"])
        if where and "except that" in clause:  # the limit and its exception share one clause
            clause = clause.split("except that")[1 if meets else 0]
        body.check("The limit is printed in that clause", re.fullmatch(r"\$?\d[\d,.]*%?( \w+)?", a["limit"].strip()) and a["limit"].strip() in clause, a["limit"])
        if where:
            body.check("The engine compared the figures correctly", a["meets_the_exception"] == meets, "%s against $%s" % (a["applicant_figure"], format(least, ",.0f")))
            body.check("The clause is the one that applies", (a["clause"] == where) == meets or "except that" in CLAUSES[where], a["clause"])

    a = engine.until("Policy clauses:\n%s\n\nQuestion: %s\n\nFirst copy the applicant's dollar figure from the question and compare it with the condition of the exception. "
                     "Then give the limit that applies, only the figure and its unit such as 12 months, and the clause number it comes from."
                     % ("\n\n".join(found.values()), x.question),
                     {"applicant_figure": str, "meets_the_exception": bool, "limit": str, "clause": str}, test)
    body.finish("%s applies (clause %s)" % (a["limit"], a["clause"]), ("The applicant's %s is %s. Clause %s asks for at least $%s, so the exception %s." % (measure, a["applicant_figure"], where, format(least, ",.0f"), "applies" if a["meets_the_exception"] else "does not apply")) if where else CLAUSES[a["clause"]], held="Ask the policy desk")
