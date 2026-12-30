"""Lease Reader. The engine finds the money terms in a lease; the body wants the sentence behind each one."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, cite, load

LEASES = {n: load(__file__, "leases/" + f) for n, f in (("retail", "lease_01_standard_retail.txt"), ("office", "lease_05_with_side_letter.txt"))}
DENIED = {"escalation": r"no\s+escalat", "expense_cap": r"no\s+cap", "renewal_option": r"no\s+renewal", "first_offer_right": r"no\s+right\s+of\s+first"}   # how a lease says it does not give one

NEEDS = {"escalation": r"increas|escalat|annual|%", "expense_cap": r"\bcap|exceed|limit|controllable", "renewal_option": r"renew|extend|extension|option", "first_offer_right": r"first (offer|refusal|deliver|give|present)|rofo|rofr"}


@app(__file__, emoji="🏬", name="Lease Reader", group="Commercial real estate",
     line="Pulls the terms that move value out of a commercial lease, each with the sentence that proves it",
     engine_does="Reads long clauses and side letters and picks out rent, escalation, caps and special rights",
     body_does="Checks each quote is really in the lease, works out yearly rent, and points out a side letter if there is one",
     system="You read commercial leases for a real estate investor. You quote the lease word for word.",
     inputs={"lease": "Lease text, with any side letter"},
     samples={"Office lease with a side letter": {"lease": LEASES["office"]}, "Standard retail lease": {"lease": LEASES["retail"]}})
def run(x, engine, body):
    body.fact("What the code sees first", "%d characters%s" % (len(x.lease), ". There is a side letter or amendment attached" if re.search(r"side letter|amendment", x.lease, re.I) else ""))

    def says_no(quote):   # "Tenant shall have no option to renew" holds the words "option to renew"
        at = re.search(r"\s+".join(map(re.escape, quote.split())), x.lease, re.I)
        before = re.split(r"[.;:\n]\s", x.lease[:at.start()])[-1] if at else ""
        return re.search(r"\b(no|not|without|waives?|never|neither|nor|deleted|removed)\b[^,]*$", before, re.I)

    def test(a):
        body.check("At least one term was found", bool(a["terms"]))
        for t in a["terms"]:
            body.check(t["term"].replace("_", " ").capitalize(), cite(t["quote"], x.lease) or (t["quote"].strip(". ").lower() == "none" and re.search(DENIED[t["term"]], x.lease, re.I)), t["quote"])
        for t in a["terms"]:
            body.check("%s: the quote is about it" % t["term"].replace("_", " ").capitalize(), re.search(NEEDS[t["term"]], t["quote"], re.I) or t["quote"].strip(". ").lower() == "none", t["quote"])
            body.check("%s: the words just before do not deny it" % t["term"].replace("_", " ").capitalize(), not says_no(t["quote"]), t["quote"])
        rent = [ln for ln in re.split(r"\n|(?<=\.)\s", x.lease) if "%.2f" % a["rent_per_sf"] in ln]
        body.check("The rent figure stands in a sentence about rent", any(re.search(r"\brent\b", ln, re.I) and not re.search(r"\b(cap|deposit)\b", ln, re.I) for ln in rent), rent[:1])
        nums = set(re.findall(r"\d[\d,]*(?:\.\d+)?", x.lease))
        body.check("Rent and area are printed in the lease", ("%.2f" % a["rent_per_sf"]) in nums and format(a["square_feet"], ",") in nums,
                   "$%.2f per square foot, %s square feet" % (a["rent_per_sf"], format(a["square_feet"], ",")))

    a = engine.until("%s\n\nGive the first-year rent per square foot and the leased area. Then quote one short passage, under 20 words, copied exactly, for "
                     "each term that is present: escalation, expense_cap, renewal_option, first_offer_right. If the lease denies a term, quote the words that deny it, such as No right of first offer." % x.lease,
                     {"rent_per_sf": float, "square_feet": int,
                      "terms": [{"term": ("escalation", "expense_cap", "renewal_option", "first_offer_right"), "quote": str}]}, test)
    body.finish("Lease summary", ["First-year rent: $%s ($%.2f x %s square feet)" % (format(round(a["rent_per_sf"] * a["square_feet"]), ","), a["rent_per_sf"], format(a["square_feet"], ","))]
                + ["%s: %s" % (t["term"].replace("_", " "), t["quote"]) for t in a["terms"]] + ["%s: not found. Look for it yourself" % k.replace("_", " ") for k in NEEDS if k not in {t["term"] for t in a["terms"]}], held="A person reads the lease")
