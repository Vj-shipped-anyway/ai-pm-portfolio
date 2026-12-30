"""CRE Deal Screener. The body rechecks the broker's arithmetic and comps; the engine decides what to do about it."""
import csv
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import about, app, project, strays

audit = project(__file__, "step_04_with_dealsentry")
COMPS, STATS = audit.load_sot_comps(), audit.load_sot_stats()
with (Path(__file__).parent / "data" / "sample_memos.csv").open(encoding="utf-8", newline="") as f:
    MEMOS = {r["memo_id"]: {"market": r["market"], "asset_class": r["asset_class"], "memo": r["memo_text"]} for r in csv.DictReader(f)}


def figure(pattern, text):
    m = re.search(pattern + r"[^$%\n]*?\$?([\d,]+(?:\.\d+)?)", text, re.I)
    return float(m.group(1).replace(",", "")) if m else None


def audit_memo(x):
    """Each check is (True, False or None when the memo does not say, what was found)."""
    cited, bad = 0, []
    for name, price in re.findall(r"^\s*Comp \d+ - ([^,]+),.*?\$([\d.,]+)/sf", x.memo, re.M | re.I):
        cited += 1
        sale = COMPS.get(name.strip().lower())
        if not sale:
            bad.append(name + " is not in the records")
        elif abs(float(sale["price_per_sf"]) - float(price.replace(",", ""))) > 0.01:
            bad.append("%s sold for $%s a square foot, not $%s" % (name, sale["price_per_sf"], price))
    noi = figure(r"Stabilized NOI[^:\n]*:", x.memo) or figure(r"NOI[^:\n]*:(?: 12 months at \$[\d,]+/mo =)?", x.memo)
    ask, cap = figure(r"Asking price:", x.memo), re.search(r"cap rate[^:\n]*:\s*([\d.]+)%", x.memo, re.I)
    going, leaving = (re.search(p + r"[^%\n]*?([\d.]+)%", x.memo, re.I) for p in ("Going-in cap", r"Exit cap \(Year \d+\)"))
    vacancy, market = re.search(r"vacancy ([\d.]+)%", x.memo, re.I), STATS.get((x.market.strip(), x.asset_class.strip()), [])
    newest = [r["vacancy_rate_pct"] for r in market if r["as_of_date"] == market[-1]["as_of_date"]]
    out = {"Comps match the sales records": (not bad if cited else None, "; ".join(bad) or "%d comps, name and price" % cited if cited else "the memo lists no comps in a form this reads")}
    if noi and ask and cap:
        real = 100 * noi / ask
        out["Cap rate recomputes"] = (abs(real - float(cap.group(1))) < 0.02, "$%s / $%s is %.2f%%, the memo says %s%%" % (format(noi, ",.0f"), format(ask, ",.0f"), real, cap.group(1)))
    else:
        out["Cap rate recomputes"] = (None, "income, price or cap rate is missing")
    if going and leaving:
        room = round(100 * (float(leaving.group(1)) - float(going.group(1))))
        out["Exit cap leaves room"] = (room >= audit.EXIT_CAP_MIN_SPREAD_BPS, "it rises %d basis points; 25 to 50 is usual" % room)
    paid = [float(COMPS[n.strip().lower()]["price_per_sf"]) for n in re.findall(r"^\s*Comp \d+ - ([^,]+),", x.memo, re.M | re.I) if n.strip().lower() in COMPS]
    asked = re.search(r"Asking price:.*?\$([\d.,]+)/sf", x.memo, re.I)
    if paid and asked:
        usual, wants = sum(paid) / len(paid), float(asked.group(1).replace(",", ""))
        out["Asking price is near the comps"] = (wants <= 1.15 * usual, "$%.2f a square foot is %d%% %s the verified comps average of $%.2f" % (wants, round(abs(100 * wants / usual - 100)), "above" if wants > usual else "below", usual))
    if vacancy and newest:
        out["Vacancy is the latest for this market"] = (float(vacancy.group(1)) in map(float, newest), "memo %s%%, latest %s%%" % (vacancy.group(1), "% or ".join(newest)))
    else:
        out["Vacancy is the latest for this market"] = (None, "no market record to compare with")
    return out


@app(__file__, emoji="🏗️", name="CRE Deal Screener", group="Commercial real estate",
     line="Reads an investment memo, rechecks its comps and cap rate, and says pursue, reprice or pass",
     engine_does="Weighs the problems, writes the screening note and the hard question for the broker",
     body_does="Looks up every comp, recomputes the cap rate, compares the price and vacancy with the market, and blocks a \"pursue\" on a memo it could not verify",
     system="You screen commercial property deals for an investor. You are brief and skeptical, and you use only the figures in front of you.",
     inputs={"market": "Submarket", "asset_class": "Asset class", "memo": "Investment memo"},
     samples={"Miami retail center": MEMOS["MEMO_04"], "Atlanta last-mile industrial": MEMOS["MEMO_01"]})
def run(x, engine, body):
    problems, unchecked = [], []
    for name, (ok, said) in audit_memo(x).items():
        if ok is None:
            unchecked.append(name)
            body.fact("Not checked: " + name, said)
        elif ok:
            body.fact(name, said)
        else:
            body.finding(name, said)
            problems.append("%s: FAILED, %s" % (name, said))
    found = "\n".join(problems + ["%s: could not be checked" % u for u in unchecked]) or "none"

    def test(n):
        body.check("No \"pursue\" on a memo with failed or unchecked facts", n["call"] != "PURSUE" or found == "none", n["call"])
        only_price = len(problems) == 1 and problems[0].startswith("Asking price") and not unchecked
        body.check("When price is the only problem, the call is about price", not only_price or n["call"] == "REPRICE", n["call"])
        body.check("The broker gets a question", n["question_for_the_broker"].strip().endswith("?"), n["question_for_the_broker"])
        body.check("The note is about this property", about(n["note"], x.memo), n["note"])
        new = strays(" ".join(v for v in n.values()), x.memo + found)
        body.check("The note uses only figures from the memo or the checks", not new, new or "all traced")
        if "Asking price is near the comps" in found:
            soft = re.search(r"\b(near|in line|close to|below|under|fair|reasonable)\b[^.]*\b(comp|average|market)", n["note"], re.I)
            body.check("The note does not call a high price normal", not soft, soft.group(0) if soft else "it is above the comps")

    n = engine.until("Memo:\n%s\n\nProblems our checks found in it:\n%s\n\nWrite the screening note in two sentences: what the property is, and the biggest reason "
                     "for your call with its figures. Then say in words what would change your mind, without suggesting a price, and ask the broker the one question that matters most. The note must argue for the same call you give. PURSUE means bid, REPRICE means the property may be fine but the price is too high, PASS means do not buy at any price."
                     % (x.memo, found), {"note": str, "call": ("PURSUE", "REPRICE", "PASS"), "what_would_change_my_mind": str, "question_for_the_broker": str}, test)
    body.finish({"PURSUE": "Pursue it", "REPRICE": "Rework the price before bidding", "PASS": "Pass on this deal"}[n["call"]], "%s\n\nWhat would change this: %s\n\nAsk the broker: %s" % (n["note"], n["what_would_change_my_mind"], n["question_for_the_broker"]), held="An analyst reads the memo")
