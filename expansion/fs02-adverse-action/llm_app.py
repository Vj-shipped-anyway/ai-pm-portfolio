"""Adverse Action Letter. The engine writes the reasons a loan was declined; the body holds any sentence that strays from the decision's codes."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from engine import app, project

tracer = project(__file__, "tracer")
lists = project(__file__, "lists")
CODES = lists.CODES
PLAIN = set("your you we our the a an is are was were has have had been be too of for to with in on at by this that it its and or than as "
            "compared relative which there recent recently amount requested application credit loan cover ve re s received made shows show".split())


def vocabulary(c):
    """The only words a sentence for code c may use: the code's own wording, its phrase list, and plain joining words."""
    return PLAIN | set(re.findall(r"[a-z]+", (CODES[c] + " " + " ".join(lists.CODE_PHRASES[c])).lower().replace("*", "")))


@app(__file__, emoji="✉️", name="Adverse Action Letter", group="Lending",
     line="Writes the reasons in a credit decline letter, one sentence per reason the decision gave, and holds any sentence that strays from its reason",
     engine_does="Turns each of the decision's reason codes into a plain sentence a customer can act on",
     body_does="Takes exactly one sentence per code, each holding its own code's wording in order and no other code's, using only that reason's own words plus plain joining words. Anything else holds the letter",
     system="You write the reasons section of a credit decline letter for a bank. State only the reasons you are given, in plain words. "
            "Never mention anything else from the file, such as age, marital status, benefits income, children or where the applicant lives.",
     inputs={"codes": "Reason codes from the decision, for example C01, C04", "file": "Other notes in the application file"},
     samples={"Two clear reasons": {"codes": "C01, C04", "file": "Applicant asked for $12,000. Monthly debt payments $2,150 on income of $4,300. Five credit inquiries in the last 90 days."},
              "A file full of things to leave out": {"codes": "C05, C02", "file": "Applicant is 67 years old, recently divorced, two dependent children. "
                    "Part of the income is public assistance. Moved to a new address last month. Credit file opened 14 months ago. "
                    "Income $2,100 a month against a requested line of $25,000."}})
def run(x, engine, body):
    codes = list(dict.fromkeys(c.strip().upper() for c in x.codes.replace(";", ",").split(",") if c.strip()))
    unknown = [c for c in codes if c not in CODES]
    if unknown or not codes:
        raise ValueError("give at least one reason code from C01 to C12" + (" (unknown: %s)" % ", ".join(unknown) if unknown else ""))
    body.fact("Reasons the decision gave", ["%s %s" % (c, CODES[c]) for c in codes])

    def test(a):
        for c in codes:
            s = a[c].strip()
            others = sorted(k for k in CODES if k != c and tracer.RX_CODE[k].search(s))
            body.check("%s is one sentence about its own reason" % c, len(tracer.sentences(s)) == 1 and bool(tracer.RX_CODE[c].search(s)) and not others,
                       s + ("  (also matches %s)" % ", ".join(others) if others else ""))
            words = re.findall(r"[a-z]+", s.lower().replace("n't", " not"))
            stray = sorted(set(w for w in words if w not in vocabulary(c) and not any(w.startswith(v) for v in vocabulary(c) if len(v) > 4)))
            own = [w[:5] for w in re.findall(r"[a-z]+", CODES[c].lower())]
            seq = iter(w[:5] for w in re.findall(r"[a-z]+", s.lower()))
            body.check("%s says the reason in its own order, with no added not" % c, all(w in seq for w in own)  # 'limits too high compared with balances' turns C08 around
                       and not (re.search(r"\b(not|never|no)\b|n't", s, re.I) and not re.search(r"\bnot\b", CODES[c], re.I)), s)
            body.check("%s uses only its own reason's words, at most 16" % c, not re.search(r"\d", s) and len(words) <= 16 and not stray, ", ".join(stray) or s)
        for kind, item, level, s in tracer.trace("\n".join("- " + a[c].strip() for c in codes), codes)["untraced"]:
            body.check("Nothing beyond the codes", False, "%s (%s): %s" % (item, kind.split("_", 1)[1], s))
    a = engine.until("Reasons from the decision:\n%s\n\nApplication file, for context only:\n%s\n\nFor each code, write one short sentence telling the applicant that reason, "
                     "in the reason's own words, starting with 'Your' or 'You'. Add no explanation and nothing from the file." % ("\n".join("%s: %s" % (c, CODES[c]) for c in codes), x.file), {c: str for c in codes}, test)
    body.finish("Letter ready to send", [a[c].strip() for c in codes], held="A person writes this letter")
