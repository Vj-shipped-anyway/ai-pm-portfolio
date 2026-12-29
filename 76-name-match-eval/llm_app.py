"""Name Screening Analyst. The engine compares two people; the body only lets it clear a hit on a hard difference."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, cite, project

screen = project(__file__, "name_match_eval")
LISTED = screen.load_watchlist(str(Path(__file__).parent / "data" / "example_watchlist.csv"))
MATCHER = screen.make_matcher("tokens", [e["name"] for e in LISTED])
ALERT = 0.70
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()


def dates(text):
    """Every full date in the text, as (year, month, day), however it is written."""
    found = {(int(y), int(m), int(d)) for y, m, d in re.findall(r"\b(\d{4})-(\d\d?)-(\d\d?)\b", text)}
    name = "(" + "|".join(MONTHS) + r")[a-z]*\.?"
    found |= {(int(y), MONTHS.index(m.lower()) + 1, int(d)) for d, m, y in re.findall(r"\b(\d\d?)(?:st|nd|rd|th)? %s,? (\d{4})\b" % name, text, re.I)}
    found |= {(int(y), MONTHS.index(m.lower()) + 1, int(d)) for m, d, y in re.findall(r"\b%s (\d\d?)(?:st|nd|rd|th)?,? (\d{4})\b" % name, text, re.I)}
    return found


@app(__file__, emoji="🪪", name="Name Screening Analyst", group="Fraud and disputes",
     line="Works a watchlist hit: is this customer the listed person, or someone with a similar name?",
     engine_does="Compares birth date, country and other details, and writes the reason for the file",
     body_does="Scores the names, and clears a hit only when both records give a full birth date and the dates differ",
     system="You review sanctions screening hits. A similar name proves nothing either way. Only two full birth dates that differ can clear a hit. A passport number changes, and so do a country and a job.",
     inputs={"customer": "Customer name", "customer_details": "What the bank knows about them", "listed_details": "What the list says"},
     samples={"Same name, 31 years apart": {"customer": "Yousef Belkor", "customer_details": "Born 1994-05-02. Nurse. Lives in Ohio.",
                                            "listed_details": "Yusuf Belkor. Born 1963-11-20. Former port director."},
              "No birth date on file": {"customer": "N. Hadani", "customer_details": "Opened the account in 2019. Works in shipping. Lives in Cyprus.",
                                        "listed_details": "Nadia Hadani. Born 1971-02-14. Runs a shipping company in Cyprus."}})
def run(x, engine, body):
    score, name = max((MATCHER.score(x.customer, e["name"]), e["name"]) for e in LISTED + [{"name": x.listed_details.split(".")[0]}])
    body.fact("Closest listed name", "%s, similarity %.2f" % (name, score))
    if score < ALERT:
        return body.release("No hit", "Below the alert line of %.2f, so no review is needed." % ALERT)

    def test(a):
        body.check("Both details were copied from the records", all(not a[k] or cite(a[k], x.customer_details if k.startswith("cus") else x.listed_details)
                                                                    for k in ("customer_value", "listed_value")), "%s | %s" % (a["customer_value"], a["listed_value"]))
        if a["decision"] == "DIFFERENT PERSON":
            ours, theirs = dates(a["customer_value"]), dates(a["listed_value"])
            body.check("Cleared on two full birth dates that differ", a["deciding_detail"] == "birth date" and len(ours) == len(theirs) == 1 and ours != theirs, a["deciding_detail"])

    a = engine.until("Customer: %s. %s\nListed person: %s\n\nPick the detail that decides it and copy its value from each record, for example Born 1980-01-01. "
                     "Leave a value empty if that record does not have it. If no detail settles it, say CANNOT TELL."
                     % (x.customer, x.customer_details, x.listed_details),
                     {"deciding_detail": ("birth date", "identity number", "country", "occupation", "none"), "customer_value": str, "listed_value": str,
                      "decision": ("SAME PERSON", "DIFFERENT PERSON", "CANNOT TELL"), "note_for_the_file": str}, test)
    if a["decision"] != "DIFFERENT PERSON":
        return body.hold("Sent to a sanctions officer: " + a["decision"].lower(), a["note_for_the_file"])
    body.finish("Hit cleared", a["note_for_the_file"], held="Sent to a sanctions officer")
