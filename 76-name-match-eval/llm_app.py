"""Name Screening Analyst. The engine compares two people; the body only lets it clear a hit on a hard difference."""
import difflib
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, project

screen = project(__file__, "name_match_eval")
LISTED = screen.load_watchlist(str(Path(__file__).parent / "data" / "example_watchlist.csv"))
MATCHER = screen.make_matcher("tokens", [e["name"] for e in LISTED])
ALERT = 0.70
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()



def words_of(name):
    """The words of a name as bare letters, without titles."""
    plain = unicodedata.normalize("NFKD", re.sub(r"['-]", "", name)).encode("ascii", "ignore").decode().lower()
    return [w for w in re.findall(r"[a-z]+", plain) if w not in ("mr", "mrs", "ms", "dr", "jr", "sr", "ii", "iii")]


def letters(name):
    """A name as one run of letters, in the order given and with the words sorted."""
    return "".join(words_of(name)), "".join(sorted(words_of(name)))


def dates(text):
    """Every full date in the text, as (year, month, day), however it is written."""
    found = {(int(y), int(m), int(d)) for y, m, d in re.findall(r"\b(\d{4})-(\d\d?)-(\d\d?)\b", text)}
    name = "(" + "|".join(MONTHS) + r")[a-z]*\.?"
    found |= {(int(y), MONTHS.index(m.lower()) + 1, int(d)) for d, m, y in re.findall(r"\b(\d\d?)(?:st|nd|rd|th)? %s,? (\d{4})\b" % name, text, re.I)}
    found |= {(int(y), MONTHS.index(m.lower()) + 1, int(d)) for m, d, y in re.findall(r"\b%s (\d\d?)(?:st|nd|rd|th)?,? (\d{4})\b" % name, text, re.I)}
    return found


@app(__file__, emoji="🪪", name="Name Screening Analyst", group="Fraud and disputes",
     line="Works a watchlist hit: is this customer the listed person, or someone with a similar name?",
     engine_does="Finds the birth date, work and place in each record, however they are written",
     body_does="Scores the names, and calls it another person only when both records give a full birth date and the years are at least two apart",
     system="You read records for sanctions screening. Copy what each record says. Never carry a detail from one record to the other.",
     inputs={"customer": "Customer name", "customer_details": "What the bank knows about them", "listed_details": "What the list says"},
     samples={"Same name, 31 years apart": {"customer": "Yousef Belkor", "customer_details": "Born 1994-05-02. Nurse. Lives in Ohio.",
                                            "listed_details": "Yusuf Belkor. Born 1963-11-20. Former port director."},
              "No birth date on file": {"customer": "N. Hadani", "customer_details": "Opened the account in 2019. Works in shipping. Lives in Cyprus.",
                                        "listed_details": "Nadia Hadani. Born 1971-02-14. Runs a shipping company in Cyprus."}})
def run(x, engine, body):
    score, name = max((MATCHER.score(x.customer, e["name"]), e["name"]) for e in LISTED + [{"name": x.listed_details.split(".")[0]}])
    listed = x.listed_details.split(".")[0]
    score = max([score] + [difflib.SequenceMatcher(None, one, two).ratio() for one, two in zip(letters(x.customer), letters(listed))])   # Bel-Kor Jr has the same letters as Belkor
    body.fact("Closest listed name", "%s, similarity %.2f" % (name, score))
    if not letters(x.customer)[0] or re.search(r"[^\W\d_a-zA-Z\u00c0-\u024f]", x.customer + listed):
        return body.hold("Sent to a sanctions officer: the name is not in Latin letters", "The matcher cannot compare it.")
    if dates(x.customer_details) & dates(x.listed_details):
        return body.hold("Sent to a sanctions officer: the same date is in both records", "Name similarity %.2f." % score)
    aliases = [re.split(r"[,(]|also known", listed)[0]] + re.findall(r"(?:also known as|aka|a\.k\.a\.|alias)\s+([A-Z][\w'-]+(?: [A-Z][\w'-]+)*)", x.listed_details)
    inside = [n for n in aliases if all(any(difflib.SequenceMatcher(None, w, c).ratio() >= 0.75 for c in words_of(x.customer)) for w in words_of(n))]
    if score < ALERT and inside:
        body.fact("The whole listed name is inside the customer's name", inside)
    if score < ALERT and not inside:
        return body.release("No hit", "The names are below the alert line of %.2f." % ALERT)

    records = {"customer": x.customer_details, "listed": x.listed_details}

    def test(a):
        for who, words in records.items():
            for k, v in a[who].items():
                body.check("%s record: the %s was copied from it" % (who.capitalize(), k.replace("_", " ")), v.strip().lower() in ("", "not given") or v.strip(" .").lower() in words.lower(), v)
            v = a[who]["birth_date"]
            body.check("%s record: that date is a birth date" % who.capitalize(), v == "not given" or any(v.lower() in s.lower() and re.search("born|birth|dob", s, re.I) for s in re.split(r"(?<=[.;])\s+", words)), v)

    a = engine.until("Customer record: %s\nListed record: %s\n\nFor each record copy the birth date, the work and the place exactly as that record writes them. Write not given when that record does not say."
                     % (x.customer_details, x.listed_details), {who: {"birth_date": str, "work": str, "place": str} for who in records}, test)
    note = ["%s: born %s, work %s, place %s" % (label, a[who]["birth_date"], a[who]["work"] or "not given", a[who]["place"] or "not given") for who, label in (("customer", x.customer), ("listed", "Listed, " + x.listed_details.split(".")[0]))]
    ours, theirs = dates(a["customer"]["birth_date"]), dates(a["listed"]["birth_date"])
    if any(len(dates(words)) > 1 for words in records.values()):
        return body.hold("Sent to a sanctions officer: a record holds more than one date", note)
    if len(ours) != 1 or len(theirs) != 1:
        return body.hold("Sent to a sanctions officer: cannot tell", ["A full birth date is missing from one record."] + note)
    apart = abs(min(ours)[0] - min(theirs)[0])
    body.fact("Birth years", "%d apart. Two or more points to another person. Less could be a typing mistake" % apart)
    if apart < 2:
        return body.hold("Sent to a sanctions officer: birth dates match or nearly match", note)
    body.hold("Sent to a sanctions officer" if body.failed else "Probably another person, born %d years apart. An officer closes it" % apart, note)
