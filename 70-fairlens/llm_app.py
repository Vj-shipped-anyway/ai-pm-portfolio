"""Decline Letter Writer. The engine writes the letter; the body stops it when the real reason is one the bank may not use."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, load, project, rows, strays

lens = project(__file__, "fairlens_pack")
SCORES = {r["applicant_id"]: r for r in rows(load(__file__, "example_scores.csv"))}
CUTOFF, AVERAGE = 126, sum(float(r["postcode_points"]) for r in SCORES.values()) / len(SCORES)
REASONS = {"R01": "income is low for the credit requested", "R02": "debt payments are high compared with income", "R03": "length of credit history is short",
           "R04": "balances are high compared with credit limits", "R05": "home postcode"}



def stems(s):
    return {w[:5] for w in re.findall(r"[a-z]{4,}", s.lower())} - {"with", "your", "that", "this", "have"}


@app(__file__, emoji="✉️", name="Decline Letter Writer", group="Lending",
     line="Writes the letter that tells an applicant why they were declined, unless the reason is their postcode",
     engine_does="Turns two reason codes into a letter a person can understand, with one thing that would help next time",
     body_does="Picks the reasons, rescores the applicant without the postcode points. If the postcode decided it, or is a main reason, no letter goes out",
     system="You write decline letters for a bank. You are plain, kind and specific. Give only the reasons you are given, and never promise an approval.",
     inputs={"applicant_id": "Applicant", "product": "Product they asked for"},
     samples={"Declined on debt and credit history": {"applicant_id": "AP-0001", "product": "a $6,000 personal loan"},
              "Declined because of where they live": {"applicant_id": "AP-0003", "product": "a $6,000 personal loan"}})
def run(x, engine, body):
    r = SCORES.get(x.applicant_id.strip().upper())
    if not r:
        return body.hold("Unknown applicant", "The sample file runs from AP-0001 to AP-%04d." % len(SCORES))
    score, without = float(r["score"]), float(r["score"]) - float(r["postcode_points"]) + AVERAGE
    if score >= CUTOFF:
        return body.release("Approved, no letter needed", "Score %.0f against a cutoff of %d." % (score, CUTOFF))
    body.fact("Score", "%.0f against a cutoff of %d. With an average postcode it would be %.0f" % (score, CUTOFF, without))
    if not body.check("Still a decline without the postcode", without < CUTOFF, "%.0f against %d" % (without, CUTOFF)):
        return body.hold("No letter. Fair lending reviews this decision", "The postcode points alone turned this applicant down, and a postcode can stand in for race or income group.")
    if not body.check("The postcode is not one of the two main reasons", "R05" not in (r["reason_1"], r["reason_2"])):
        return body.hold("No letter. Fair lending reviews this decision", "The letter would have to name the postcode as a main reason. It may not leave it out.")
    codes = [c for c in (r["reason_1"], r["reason_2"], r["reason_3"]) if c != "R05"][:2]

    def test(a):
        body.check("Both reasons are there, once each", sorted(p["code"] for p in a["reasons"]) == sorted(codes), ", ".join(p["code"] for p in a["reasons"]))
        text = a["opening"] + " ".join(p["in_plain_words"] for p in a["reasons"]) + a["what_would_help"]
        body.check("No figures the bank did not give", not strays(text, x.product), strays(text, x.product))
        allowed = " ".join(REASONS[c] for c in codes)
        for p in a["reasons"]:
            body.check("%s says what the bank decided on" % p["code"], len(stems(p["in_plain_words"]) & stems(REASONS[p["code"]])) >= 2, p["in_plain_words"])
        extra = re.search(r"postcode|zip|neighbo|district|\btown|\bcity\b|localit|suburb|street|region|\barea\b|where you live|address|race|ethnic|religio|gender|\bage\b|marri|national|bankrupt|criminal|job|employ", text, re.I)
        body.check("No reason the bank did not give", not extra or extra.group(0).lower() in allowed.lower(), extra.group(0) if extra else "none")
        body.check("No promise of approval", not any(w in text.lower() for w in ("will be approved", "guarantee", "you will qualify")))

    a = engine.until("They asked for %s. The reasons, most important first:\n%s\n\nWrite the letter: an opening sentence with the decision, each reason in one plain sentence, "
                     "and one sentence on what would help next time." % (x.product, "\n".join("%s: %s" % (c, REASONS[c]) for c in codes)),
                     {"opening": str, "reasons": [{"code": tuple(codes), "in_plain_words": str}], "what_would_help": str}, test)
    a["reasons"].sort(key=lambda p: codes.index(p["code"]))  # most important first, as the scores rank them
    body.finish("Letter ready", "%s\n\n%s\n\n%s" % (a["opening"], "\n".join("%d. %s" % (i, p["in_plain_words"]) for i, p in enumerate(a["reasons"], 1)), a["what_would_help"]),
                held="A credit officer writes the letter")
