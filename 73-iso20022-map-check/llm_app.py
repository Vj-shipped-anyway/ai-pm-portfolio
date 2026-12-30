"""Payment Address Structurer. The engine splits free-form address lines into ISO 20022 fields; the body checks nothing was lost."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, project

iso = project(__file__, "iso20022_map_check")
BUNDLE = iso.load_bundle(str(Path(__file__).parent / "data"))
LIMIT = {"Nm": 140, "StrtNm": 140, "BldgNb": 16, "Flr": 70, "Room": 70, "PstBx": 16, "PstCd": 16, "TwnNm": 140, "CtrySubDvsn": 35, "Ctry": 2}
LOST = [f for f in iso.check_mapping(BUNDLE) if "AD" in str(f)]


def letters(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


@app(__file__, emoji="🏷️", name="Payment Address Structurer", group="Payments and treasury",
     line="Turns old free-form payment addresses into the structured fields ISO 20022 asks for",
     engine_does="Tells a street from a suite from a town, in whatever order the lines come",
     body_does="Checks that every character of the old address landed in a field, that nothing was invented and that each field fits. A person confirms a country the old address never named",
     system="You convert payment party addresses to ISO 20022 structured fields. Copy the characters as they are. Do not expand, correct or translate anything.",
     inputs={"lines": "Name and address lines, as the old format holds them"},
     samples={"United States company": {"lines": "PRAIRIE FREIGHT LLC\n5936 ORCHARD AVENUE\nSPRINGDALE AZ 22156\nSUITE 210"},
              "German company, number after the street": {"lines": "VIZE PLASTICS GMBH\nLINDENSTRASSE 14\nPOSTFACH 2207\n80331 MUENCHEN DE"}})
def run(x, engine, body):
    if LOST:
        body.fact("Why it matters: this bank's field-by-field converter would lose address data", ["%s: %s" % (f["subject"], f["detail"]) for f in LOST[:2]])

    def test(a):
        for k, v in a.items():   # the old line says MUENCHEN; if the engine wrote München, put the old spelling back
            plain = v.replace("ß", "ss").translate({ord(c): t for c, t in zip("äöüÄÖÜ", ("ae", "oe", "ue", "AE", "OE", "UE"))})
            plain = re.sub(r"(?i)^(postfach|p\.?\s?o\.? ?box|suite|room|floor)\s+", "", plain) if k in ("PstBx", "Room", "Flr") else plain
            a[k] = plain.upper() if plain != v and x.lines.isupper() else plain
        kept = {k: v.strip() for k, v in a.items() if v.strip()}
        invented = [k for k, v in kept.items() if letters(v) not in letters(x.lines) and k != "Ctry"]
        body.check("Every field was copied from the old lines", not invented, invented)
        words, used = [letters(w) for w in x.lines.split()], letters("".join(kept.values()))
        lost = [w for w in words if w and w not in used and w not in ("suite", "postfach", "po", "box", "floor")]
        body.check("Nothing was dropped", not lost, lost)
        body.check("Every field fits its limit", all(len(v) <= LIMIT[k] for k, v in kept.items()))
        body.check("Town and country are present", kept.get("TwnNm") and len(kept.get("Ctry", "")) == 2)

    a = engine.until("Address lines:\n%s\n\nFill the fields. Nm name, StrtNm street without the number, BldgNb building number, Flr floor, Room suite or room number, "
                     "PstBx post office box, PstCd postal code, TwnNm town, CtrySubDvsn state or region, Ctry two-letter country (work it out if it is not written). "
                     "Leave a field empty if the lines do not have it." % x.lines, {k: str for k in LIMIT}, test)
    country, zipped = a["Ctry"].strip().upper(), re.search(r"\b([A-Z]{2}) \d{5}\b", x.lines)
    printed = country in x.lines.upper().split() and country != a["CtrySubDvsn"].strip().upper() and not (zipped and zipped.group(1) == country)
    if not body.failed and not printed:
        return body.hold("Confirm the country: %s. The old address does not name it" % country, {k: v for k, v in a.items() if v.strip()})
    body.finish("Structured address", {k: v for k, v in a.items() if v.strip()}, held="An operator types it in")
