"""The refinance test, and a check of it against what later happened.

A balloon loan ends in one large payment, which the owner nearly always funds with a new loan. So a year
before the due date we ask: at the interest rates of that day, how much of the debt would a new lender cover?

    new loan = the smaller of  (income / 1.25) / yearly payment per dollar   and   75% of value
    coverage = new loan / debt still owed

1.25 and 75% are settings, not regulation. Only figures filed by the test date are used. Outcomes come from
later filings and never reach the test.

    python3 refinance.py LOANS.duckdb [--sealed]
"""
import collections, datetime as dt, random, re, statistics, sys
import history

DSCR, LTV, YEARS = 1.25, 0.75, 30


def constant(rate, years=YEARS):
    m = rate / 12
    return 12 * m / (1 - (1 + m) ** (-12 * years))


class Market:
    """Median rate on ten-year loans in these filings, made in the nine months before a date and already on file by it."""

    def __init__(self, loans):
        self.seen = [(l["orig_date"], l["snaps"][0]["at"] + dt.timedelta(days=30), l["rate"])  # filed within weeks of the period end
                     for l in loans
                     if l["orig_date"] and l["rate"] and 0.02 < l["rate"] < 0.12]
        self.memo = {}

    def at(self, day):
        if day not in self.memo:
            r = [x for made, filed, x in self.seen if day - dt.timedelta(days=274) <= made and filed <= day]
            self.memo[day] = statistics.median(r) if len(r) >= 20 else None
        return self.memo[day]


def test(loan, snap, rate):
    """None for any part the filings do not support."""
    owed = snap["bal"] * loan["whole"] if snap["bal"] and loan["whole"] and not snap.get("clash") else None
    noi, value = snap.get("noi"), snap.get("val") or loan["val0"]
    by_income = noi / DSCR / constant(rate) if noi and noi > 0 and rate else 0 if noi is not None and noi <= 0 else None
    by_value = value * LTV if value else None
    cover = min(by_income, by_value) / owed if owed and by_income is not None and by_value is not None else None
    return {"owed": owed, "by_income": by_income, "by_value": by_value, "coverage": cover, "rate": rate,
            "ltv": owed / value if owed and value else None, "debt_yield": noi / owed if owed and noi else None}


def cases(loans, start, stop, lead=365, window=200, follow=95):
    """Loans due between two dates, as they stood about a year earlier. Every one has the same follow-up."""
    why, out, seen = collections.Counter(), [], set()
    for l in loans:
        e, due = l["ending"], l["maturity"]
        if not due or not start <= due < stop:
            continue
        why["due in this period"] += 1
        if l["trust_last"] <= due + dt.timedelta(days=follow):
            why["- filings stop too soon after the due date"] += 1
            continue
        past = [s for s in l["snaps"] if s["at"] <= due - dt.timedelta(days=lead)]
        s = past[-1] if past else None
        if not s or (due - s["at"]).days > lead + window or not s["bal"] or s["bal"] <= 1 or (e and e["when"] <= s["at"]):
            gone = not s or not s["bal"] or s["bal"] <= 1 or (e and e["when"] <= s["at"])
            why["- already repaid, or not yet in a trust, a year before" if gone else "- our copy has no filing close to a year before"] += 1
            continue
        if s["defeased"] == "F":
            why["- already backed by government bonds"] += 1
            continue
        if (s["maturity"] and s["maturity"] > due) or (s["mod_maturity"] and s["mod_maturity"] > due):
            why["- due date already moved by then"] += 1
            continue
        same = {(re.sub(r"\W", "", (l["name"] or str(id(l))).lower())[:14], due.year, due.month, round((l["val0"] or 0) / 1e6))}
        if l["val0"] and l["noi0"]:
            same.add((due.year, round(l["val0"] / 1e5), round(l["noi0"] / 1e4)))  # the same property under another spelling
        if s.get("val") and s.get("noi"):
            same.add((due.year, round(s["val"] / 1e5), round(s["noi"] / 1e4)))
        if same & seen:
            why["- another slice of a loan already counted"] += 1
            continue
        seen |= same
        if not e or e["what"] == "left_unexplained":
            why["- ending not recorded"] += 1
            continue
        out.append((l, s, e["what"] == "paid"))
    return out, why


def auc(score, good):
    """Chance that a random repaid loan scores above a random unpaid one. 0.5 is a coin toss."""
    pairs = sorted(zip(score, good))
    ranks, i = {}, 0
    while i < len(pairs):
        j = i
        while j < len(pairs) and pairs[j][0] == pairs[i][0]:
            j += 1
        for k in range(i, j):
            ranks[k] = (i + j + 1) / 2
        i = j
    p = sum(good)
    n = len(good) - p
    return (sum(r for k, r in ranks.items() if pairs[k][1]) - p * (p + 1) / 2) / (p * n) if p and n else None


def group(l):
    """Loans made the same day by one lender and due the same day are treated as one event."""
    return l["orig_date"], l["maturity"], l["originator"]


def spread(rows, f, g=None, rounds=1000):
    """95% interval for ranking power (or a difference), resampling whole groups of related loans."""
    pots = collections.defaultdict(list)
    for r in rows:
        pots[group(r[0])].append(r)
    pots, rnd, out = list(pots.values()), random.Random(7), []
    for _ in range(rounds):
        pick = [r for p in rnd.choices(pots, k=len(pots)) for r in p]
        good = [r[3] for r in pick]
        a = auc([f(r) for r in pick], good)
        b = auc([g(r) for r in pick], good) if g and a is not None else 0
        if a is not None:
            out.append(a - b)
    out.sort()
    return out[int(.025 * len(out))], out[int(.975 * len(out)) - 1]


MEASURES = {"refinance coverage": lambda r: r[2]["coverage"], "debt yield": lambda r: r[2]["debt_yield"] or 0,
            "debt coverage today": lambda r: r[1]["dscr"], "loan to value, low is good": lambda r: -(r[2]["ltv"] or 9)}
BANDS = ((0, .75), (.75, 1), (1, 1.25), (1.25, 1.75), (1.75, 1e9))


def report(name, loans, market, start, stop):
    found, why = cases(loans, start, stop)
    print(f"\n== {name}: due {start} to {stop}")
    for k, v in why.items():
        print(f"   {v:5d}  {k}")
    data = [(l, s, test(l, s, market.at(s["at"])), g) for l, s, g in found]
    print(f"   {len(data):5d}  tested:", dict(collections.Counter(l["ending"]["what"] for l, *_ in data)))
    full = [d for d in data if d[2]["coverage"] is not None and d[1].get("dscr")]
    for part, rows in (("all with every figure", full), ("one-trust loans only", [d for d in full if d[0]["whole"] == 1])):
        good = [d[3] for d in rows]
        print(f"   {part}: {len(rows)} loans, {len(good) - sum(good)} not repaid, {len({group(d[0]) for d in rows})} independent groups")
        if not 0 < sum(good) < len(good):
            continue
        for m, f in MEASURES.items():
            lo, hi = spread(rows, f)
            print(f"      ranking power, {m}: {auc([f(d) for d in rows], good):.2f}  ({lo:.2f} to {hi:.2f})")
        lo, hi = spread(rows, MEASURES["refinance coverage"], MEASURES["debt yield"])
        print(f"      refinance coverage minus debt yield: {lo:+.2f} to {hi:+.2f}")
        for lo, hi in BANDS:
            b = [d[3] for d in rows if lo <= d[2]["coverage"] < hi]
            print(f"      coverage {lo:.2f} to {hi:.4g}: {len(b) - sum(b)} of {len(b)} not repaid")
    return data


def main():
    loans = list(history.load(sys.argv[1]))
    market = Market(loans)
    print("loans", len(loans))
    report("development", loans, market, dt.date(2017, 1, 1), dt.date(2024, 7, 1))
    if "--sealed" in sys.argv:
        report("sealed", loans, market, dt.date(2024, 7, 1), dt.date(2026, 9, 1))


if __name__ == "__main__":
    main()
