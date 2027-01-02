"""Pick every loan no model has scored yet, and write the case data without its ending.

    python3 select.py LOANS.duckdb PLACES.json USED_KEY.json USED_SHOWN.json OUT_DIR

OUT_DIR gets cases.json (figures only, shuffled, no ending) and truth.json (endings, kept apart; waiting loans have none).
Nothing here compares an ending with any figure. Loan data stays outside the repository.
"""
import datetime as dt, json, os, random, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../loans"))
import history
from export import record
from refinance import Market, cases, test

D, WINDOW = dt.date, 1100


def marks(l):
    """Names a loan by property and due month, and by value and income, so another slice of a used loan is not called new."""
    out = {(re.sub(r"\W", "", (l["name"] or str((l["cik"], l["asset"]))).lower())[:14], l["maturity"].year, l["maturity"].month)}
    if l["val0"] and l["noi0"]:
        out.add((round(l["val0"] / 1e5), round(l["noi0"] / 1e4)))
    return out


def main():
    db, place, key, shown, out = sys.argv[1:6]
    where, loans = json.load(open(place)), list(history.load(db))
    market = Market(loans)
    shown = {p["id"]: p for p in json.load(open(shown))}
    used = {(shown[i]["cik"], shown[i]["asset"]) for i in json.load(open(key)).values()}
    taken = set().union(*[marks(l) for l in loans if (l["cik"], l["asset"]) in used])

    def whole(l, s):
        return test(l, s, market.at(s["at"]))["coverage"] is not None and s.get("dscr") and s.get("occ")

    def fresh(l):
        return (l["cik"], l["asset"]) not in used and not marks(l) & taken

    picked, count = [], {}
    for name, a, b, window in (("older", D(2017, 1, 1), D(2024, 7, 1), 200), ("new", D(2024, 7, 1), D(2026, 12, 31), WINDOW)):
        found, why = cases(loans, a, b, window=window)
        rows = [(name, l, s, good) for l, s, good in found if whole(l, s) and fresh(l)]
        count[name] = {"funnel": dict(why), "ending_known": len(found), "every_figure": sum(bool(whole(l, s)) for l, s, _ in found), "unscored": len(rows)}
        picked += rows
    for _, l, _, _ in picked:
        taken |= marks(l)  # a waiting loan must not be another slice of one already in
    last = max(l["trust_last"] for l in loans)
    for l in loans:  # due too recently for the ending to be settled: forecast now, score later
        due = l["maturity"]
        if not due or not D(2026, 7, 1) <= due < D(2027, 1, 1) or l["trust_last"] > due + dt.timedelta(days=95):
            continue
        past = [s for s in l["snaps"] if s["at"] <= due - dt.timedelta(days=365)]
        s = past[-1] if past else None
        if not s or (due - s["at"]).days > 365 + WINDOW or not s["bal"] or s["bal"] <= 1 or s["defeased"] == "F" or not whole(l, s) or not fresh(l):
            continue
        if l["ending"] and l["ending"]["when"] <= s["at"]:
            continue  # as in the first test: gone by the date of its own file
        if (s["maturity"] and s["maturity"] > due) or (s["mod_maturity"] and s["mod_maturity"] > due):
            continue
        taken |= marks(l)
        picked.append(("waiting", l, s, None))
    waiting = [l for name, l, _, _ in picked if name == "waiting"]
    count["waiting"] = {"unscored": len(waiting), "ending_already_in_our_copy_but_not_opened": sum(bool(l["ending"]) for l in waiting)}
    random.Random(20270102).shuffle(picked)
    shown_to_models, truth = [], {}
    for i, (name, l, s, good) in enumerate(picked):
        c = f"L{i + 1:03d}"
        shown_to_models.append({**record(l, s, market, where), "id": c})
        t = test(l, s, market.at(s["at"]))
        truth[c] = {"set": name, "repaid": good, "pot": [str(l["orig_date"]), str(l["maturity"])], "debt_yield": t["debt_yield"], "coverage": t["coverage"],
                    "trouble": bool(s["special"] or s["status"] in {"1", "2", "3", "6", "4", "5"}), "one_trust": l["whole"] == 1, "lead_days": (l["maturity"] - s["at"]).days,
                    "cik": l["cik"], "asset": l["asset"]}
    os.makedirs(out, exist_ok=True)
    json.dump(shown_to_models, open(f"{out}/cases.json", "w"))
    json.dump(truth, open(f"{out}/truth.json", "w"))
    count["filings_to"] = str(last)
    json.dump(count, open(f"{out}/counts.json", "w"), indent=1)
    print({k: v["unscored"] for k, v in count.items() if k != "filings_to"}, "filings to", last)


if __name__ == "__main__":
    main()
