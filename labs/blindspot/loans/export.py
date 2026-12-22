"""Write the page's data: past loans with their endings, loans due in 2027, and the test results.

Property names, addresses and tenants stay out. Each loan keeps its filing number so a figure can be traced.

    python3 export.py LOANS.duckdb PLACES.json OUT_DIR
"""
import collections, datetime as dt, json, os, random, re, sys
import history, places
from refinance import Market, auc, cases, test, group, spread, MEASURES

KIND = {"OF": "Office", "RT": "Retail", "MF": "Apartments", "LO": "Hotel", "IN": "Industrial", "WH": "Warehouse", "SS": "Self storage",
        "MU": "Mixed use", "MH": "Manufactured homes", "HC": "Health care", "CH": "Co-op housing", "SE": "Securities"}
STATUS = {"0": "paid up", "A": "in grace period", "B": "under 30 days late", "1": "30 to 59 days late", "2": "60 to 89 days late",
          "3": "90 or more days late", "6": "over 120 days late", "4": "past due date, still paying", "5": "past due date, not paying"}


PARITY = []  # the Python answer for each record, in order, for the page's own test


def day(d):
    return d.isoformat() if d else None


def r(x, n=0):
    return None if x is None else round(x, n) if n else int(round(x))


def flood(loan, where):
    found = [where.get(k) for s in loan["sites"] if (k := places.key(s))]
    zones = [f["flood"] for f in found if f and f.get("flood") and f["flood"].get("zone")]
    if not zones:
        return None
    return {"checked": len(zones), "of": len(loan["sites"]), "high": sum(bool(z["sfha"]) for z in zones)}


def record(loan, snap, market, where):
    rate = market.at(snap["at"])
    t = test(loan, snap, rate)
    PARITY.append(t["coverage"])
    states = {s["state"] for s in loan["sites"] if s["state"]}
    share = snap.get("ten1_sf") / loan["sqft"] if snap.get("ten1_sf") and loan["sqft"] and snap["ten1_sf"] <= loan["sqft"] else None
    past = [s for s in loan["snaps"] if s["at"] <= snap["at"]]
    return {
        "kind": KIND.get(loan["type"], "Other"), "state": states.pop() if len(states) == 1 else "Several states" if states else None,
        "sites": len(loan["sites"]) or None, "built": r(loan["built"]), "sqft": r(loan["sqft"]), "units": r(loan["units"]),
        "made": day(loan["orig_date"]), "due": day(loan["maturity"]), "at": day(snap["at"]), "loan_rate": r(loan["rate"], 5),
        "owed": r(t["owed"]), "split": bool(loan["whole"] and loan["whole"] > 1), "clash": bool(snap["clash"]) or None, "market": r(rate, 5),
        "value": r(snap.get("val") or loan["val0"]), "value_on": day(snap.get("val_date") if snap.get("val") else loan["val0_date"]), "value0": r(loan["val0"]),
        "noi": r(snap.get("noi")), "noi_to": day(snap.get("noi_to")), "noi0": r(loan["noi0"]),
        "dscr": r(snap.get("dscr"), 2), "dscr0": r(loan["dscr0"], 2), "occ": r(snap.get("occ"), 3), "occ0": r(loan["occ0"], 3),
        "tenant": r(share, 3), "tenant_to": day(snap.get("ten1_exp")) if share else None,
        "status": STATUS.get(snap["status"]), "special": snap["special"], "modified": bool(snap["modified"] and snap["modified"] <= snap["at"]),
        "flood": flood(loan, where), "cik": loan["cik"], "acc": snap["acc"], "asset": loan["asset"],
        "hist": [[day(s["at"]), r(s.get("noi")), r(s.get("occ"), 3), r(s.get("dscr"), 2), s["status"], int(s["special"])] for s in past],
    }


def earlier(p, known):
    """Endings already known on this file's date: [all, not repaid, same kind, same kind not repaid]."""
    then = [(k, good) for when, k, good in known if when <= dt.date.fromisoformat(p["at"])]
    like = [g for k, g in then if k == p["kind"]]
    return [len(then), sum(not g for _, g in then), len(like), sum(not g for g in like)]


def due_2027(loans):
    out, seen = [], {}
    for l in loans:
        s = l["snaps"][-1]
        due = s["maturity"] or l["maturity"]
        if not due or due.year != 2027 or s["at"] < l["trust_last"] or s["at"] < dt.date(2026, 9, 1) or not s["bal"] or s["bal"] <= 1 or s["defeased"] == "F":
            continue
        if l["type"] == "CH":
            continue  # a co-op's income is not run for profit, so the refinance test does not fit
        if s["mod_maturity"] and s["mod_maturity"] > dt.date(2027, 12, 31):
            continue
        k = {(re.sub(r"\W", "", (l["name"] or str((l["cik"], l["asset"]))).lower())[:14], due.month, round((l["val0"] or 0) / 1e6))}
        if l["val0"] and l["noi0"]:
            k.add((round(l["val0"] / 1e5), round(l["noi0"] / 1e4)))
        if s.get("val") and s.get("noi"):
            k.add((round(s["val"] / 1e5), round(s["noi"] / 1e4)))
        place = {(re.sub(r"\W", "", str(p["address"]).lower())[:14], str(p["zip"])[:5]) for p in l["sites"] if p["address"] and p["zip"]}
        k.add(tuple(sorted(place))) if place else None
        owed = s["bal"] * l["whole"] if l["whole"] and not s["clash"] else None
        first = next((seen[x] for x in k if x in seen), None)
        if first is not None:  # the same property through another trust; if the two inferred debts disagree, trust neither
            was = out[first][1]
            whole = out[first][0]["whole"]
            if owed and whole and not was["clash"] and abs(owed / (was["bal"] * whole) - 1) > 0.1:
                out[first] = (out[first][0], dict(was, clash=True))
            seen.update(dict.fromkeys(k, first))
            continue
        seen.update(dict.fromkeys(k, len(out)))
        out.append((dict(l, maturity=due), s))
    return out


def scores(data):
    full = [d for d in data if d[2]["coverage"] is not None and d[1].get("dscr")]
    out = {}
    for name, rows in (("all", full), ("one_trust", [d for d in full if d[0]["whole"] == 1])):
        good = [d[3] for d in rows]
        out[name] = {"n": len(rows), "not_repaid": len(good) - sum(good), "groups": len({group(d[0]) for d in rows}), "power": {}}
        for m, f in MEASURES.items():
            lo, hi = spread(rows, f)
            out[name]["power"][m] = [round(auc([f(d) for d in rows], good), 3), round(lo, 3), round(hi, 3)]
        lo, hi = spread(rows, MEASURES["refinance coverage"], MEASURES["debt yield"])
        out[name]["difference"] = [round(lo, 3), round(hi, 3)]
    return out


def main():
    db, place, out = sys.argv[1:4]
    where = json.load(open(place)) if os.path.exists(place) else {}
    loans = list(history.load(db))
    market = Market(loans)
    os.makedirs(out, exist_ok=True)
    meta = {"loans": len(loans), "trusts": len({l["cik"] for l in loans}), "last": day(max(l["trust_last"] for l in loans)), "tests": {}}
    past = []
    for name, a, b in (("development", dt.date(2017, 1, 1), dt.date(2024, 7, 1)), ("sealed", dt.date(2024, 7, 1), dt.date(2026, 9, 1))):
        found, why = cases(loans, a, b)
        data = [(l, s, test(l, s, market.at(s["at"])), g) for l, s, g in found]
        ends = collections.Counter(l["ending"]["what"] for l, *_ in data)
        meta["tests"][name] = {"from": day(a), "to": day(b), "funnel": dict(why), "tested": len(data), "by_half": dict(sorted(collections.Counter(f"{l['maturity'].year} {'first' if l['maturity'].month < 7 else 'second'} half" for l, *_ in data).items())), "endings": dict(ends), **scores(data)}
        for l, s, t, g in data:
            if t["coverage"] is not None and s.get("dscr") and s.get("occ"):
                e = l["ending"]
                past.append({**record(l, s, market, where), "set": name, "repaid": g, "end": {"what": e["what"], "when": day(e["when"]), "loss": r(e["loss"]), "acc": e["acc"]}})
    for p, c in zip(past, PARITY):
        p["_c"] = c
    split = len(past)
    random.Random(20261222).shuffle(past)
    for i, p in enumerate(past):
        p["id"] = f"P{i + 1:03d}"
    known = [(dt.date.fromisoformat(p["due"]) + dt.timedelta(days=95), p["kind"], p["repaid"]) for p in past]
    for p in past:
        p["seen"] = earlier(p, known)
    ten = [p["id"] for p in past if p["set"] == "sealed" and p["owed"] and p["owed"] > 5e6 and 0.75 < p["_c"] < 1.35][:10]
    meta["ten"] = ten  # close calls, in shuffled order, chosen by this rule and nothing else
    wall = [record(l, s, market, where) for l, s in due_2027(loans)]
    for p, c in zip(wall, PARITY[split:]):
        p["_c"] = c
    wall.sort(key=lambda x: (x["due"], -(x["owed"] or 0)))
    for i, p in enumerate(wall):
        p["seen"] = earlier(p, known)
        p["id"] = f"D{i + 1:04d}"
    today = max(l["trust_last"] for l in loans)
    meta["market"] = r(market.at(today), 5)
    meta["market_history"] = [[day(d), r(market.at(d), 5)] for y in range(2018, 2027) for m in (1, 4, 7, 10) if (d := dt.date(y, m, 1)) and market.at(d)]
    blind = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../eval/blind/result.json")
    meta["blind"] = json.load(open(blind)) if os.path.exists(blind) else None
    ends = sorted(w["noi_to"] for w in wall if w["noi_to"])
    meta["wall_income"] = {"middle": ends[len(ends) // 2], "from": ends[len(ends) // 10], "to": ends[-1]}
    meta["playable"], meta["wall"] = len(past), len(wall)
    json.dump({p["id"]: p.pop("_c") for p in past + wall}, open(f"{out}/parity.json", "w"))
    for name, data in (("past", past), ("due", wall)):
        with open(f"{out}/{name}.json", "w") as f:
            f.write("[\n" + ",\n".join(json.dumps(p, separators=(",", ":")) for p in data) + "\n]\n")
    json.dump(meta, open(f"{out}/meta.json", "w"), indent=1)
    print(f"past loans {len(past)}, due in 2027 {len(wall)}, market rate {meta['market']}")


if __name__ == "__main__":
    main()
