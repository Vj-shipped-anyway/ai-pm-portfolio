"""One record per loan with its quarterly history, corrected figures and what happened at maturity.

Corrections, each checked against the filings:
  * Big loans are split across trusts. The trust's balance is only a slice, while value and income are
    for the whole property. The whole debt is inferred from debt service: (income / coverage) / this slice's payment.
  * The latest income often covers 3, 6 or 9 months. It is scaled to a year unless the filed debt payments
    show it already is one.
  * Where a later full year of filed payments disagrees with the inferred debt by more than a quarter, the debt is
    treated as unknown from then on. Some big loans carry debt that the first filing leaves out.
  * Portfolio loans list each property on its own row; those are summed only when every one reports.
"""
import collections, datetime as dt, json, math, re, statistics, sys
import duckdb

UMBRELLA = re.compile(r"_(inc|llc|corp|l_p)_\d+$", re.I)  # depositors file a pool once, before its trust does
DAY = dt.timedelta(days=1)
PAID, SOLD = {"2", "5", "8", "9"}, {"3", "6", "7"}


def cik(trust):
    return int(trust.rsplit("_", 1)[1])


def parent(asset):
    return re.split(r"[.\-]", asset)[0]


def rate(x):
    return None if not x or x <= 0 else x / 100 if x > 1 else x


def share(x):
    """Occupancy is filed as 0.95 by some trusts and 95 by others."""
    x = x / 100 if x and x > 1.5 else x
    return x if x and 0 < x <= 1 else None


def payment(o):
    """A year of scheduled payments on this trust's slice, as filed or worked out from the loan terms."""
    if o["pi0"]:
        return o["pi0"] * 12
    r, bal = rate(o["orig_rate"]), o["bal_securitization"] or o["orig_amount"]
    if not r or not bal:
        return None
    if o["io"] or not o["amort_term"]:
        return bal * r
    m = r / 12
    return bal * m / (1 - (1 + m) ** -o["amort_term"]) * 12


def total(rows, key):
    vals = [r[key] for r in rows]
    return sum(vals) if vals and all(v is not None for v in vals) else None


def to_year(src, debt_year):
    """What to multiply the latest income by to get twelve months, or None if it cannot be told.

    About a quarter of the 6 and 9 month figures are already annual. The debt payments filed beside the
    income show which: if they equal a full year of payments, so does the income.
    """
    spans = [(p["fin_end"] - p["fin_start"]).days + 1 for p in src if p["fin_start"] and p["fin_end"]]
    if len(spans) != len(src) or not spans or not 80 <= min(spans) <= max(spans) <= 400:
        return None
    full, paid = 365 / statistics.median(spans), total(src, "ds")
    if not paid or paid <= 0 or not debt_year:
        return full if full < 1.06 else None
    off = {f: abs(math.log(paid / debt_year * f)) for f in (1, full)}
    best = min(off, key=off.get)
    return best if off[best] < math.log(1.5) else None


def rows(db, sql):
    cur = db.execute(sql)
    names = [c[0] for c in cur.description]
    while chunk := cur.fetchmany(20000):
        for r in chunk:
            yield dict(zip(names, r))


def load(path):
    db = duckdb.connect(path, read_only=True)
    props = collections.defaultdict(list)
    for p in rows(db, "SELECT * FROM prop"):
        if p["asset"]:
            props[p["trust"], p["accession"], parent(p["asset"])].append(p)
    loans, last = collections.defaultdict(dict), {}
    for o in rows(db, "SELECT * FROM obs WHERE orig_amount IS NOT NULL AND asset IS NOT NULL AND period_end IS NOT NULL"):
        if UMBRELLA.search(o["trust"]):
            continue
        c = cik(o["trust"])
        last[c] = max(last.get(c, dt.date.min), o["period_end"])
        old = loans[c, o["asset"]].get(o["period_end"])
        if not old or o["accession"][10:] > old["accession"][10:]:
            loans[c, o["asset"]][o["period_end"]] = o
    for (c, asset), seen in loans.items():
        if parent(asset) != asset and (c, parent(asset)) in loans:
            continue  # some filings repeat the loan's terms on each property row
        yield build(c, asset, [seen[k] for k in sorted(seen)], props, last[c])


def build(c, asset, obs, props, trust_last):
    first, snaps, carry, sites, info = obs[0], [], {}, {}, {}
    whole, clash, full_year, full_paid = None, False, None, None
    for o in obs:
        ps = props.get((o["trust"], o["accession"], parent(asset)), [])
        top = [p for p in ps if p["asset"] == asset and p["idx"] == -1]
        parts = [p for p in ps if (p["asset"] != asset and asset == parent(asset)) or (p["asset"] == asset and p["idx"] >= 0)]
        main = top[0] if top else None
        src = top if top else parts
        for p in parts or top:
            if p["city"] or p["address"]:
                sites[p["asset"], p["idx"]] = {k: p[k] for k in ("address", "city", "state", "zip", "county", "type", "name")}
        got = {k: total(src, k) for k in ("val0", "noi0", "ncf0", "val", "sqft", "units", "noi")}
        for k in ("val0", "noi0", "ncf0", "sqft", "units"):
            if got[k] and k not in info:
                info[k] = got[k]
        if main:
            for k in ("name", "type", "dscr0", "dscr0_ncf", "occ0", "val0_date", "built", "renovated"):
                if main[k] is not None:
                    info.setdefault(k, main[k])
            info["defeased"] = main["defeased"] or info.get("defeased")  # as of this filing; copied into the snapshot below
        elif parts:
            info.setdefault("type", parts[0]["type"] if len({p["type"] for p in parts}) == 1 else "98")
            info.setdefault("name", parts[0]["name"])
        slice_year = payment(o)
        if whole is None and o["structure"] == "WL":
            whole = 1.0
        if whole is None and info.get("noi0") and info.get("dscr0") and slice_year:
            ratio = info["noi0"] / info["dscr0"] / slice_year
            if 0.9 < ratio < 40:
                whole = ratio if ratio > 1.05 else 1.0
        now = {}
        if src:
            now_year = o["due"] * 12 if o["due"] and slice_year and 0.5 < o["due"] * 12 / slice_year < 2 else slice_year
            spans = [(p["fin_end"] - p["fin_start"]).days + 1 for p in src if p["fin_start"] and p["fin_end"]]
            annual = len(spans) == len(src) and all(350 <= d <= 380 for d in spans)
            paid = total(src, "ds")
            if annual and paid and paid > 0 and whole and now_year:
                low, high = sorted((slice_year * whole, now_year * whole))
                clash = clash or not low / 1.25 <= paid <= high * 1.25
            scale = 1 if annual else to_year(src, full_paid if clash else now_year and whole and now_year * whole)
            if scale and got["noi"] and full_year and not annual:
                other = 365 / statistics.median(spans) if scale == 1 else 1
                if got["noi"] * scale < 0.6 * full_year and abs(got["noi"] * other / full_year - 1) < 0.25 and to_year(src, full_paid) != scale:
                    scale = None  # looks like a part-year figure, and last year's payments do not settle it
            if annual and got["noi"]:
                full_year, full_paid = got["noi"], paid
            if scale and got["noi"] is not None:
                now.update(noi=got["noi"] * scale, noi_to=max(p["fin_end"] for p in src), noi_from=min(p["fin_start"] for p in src))
            if got["val"] and main and main["val_date"]:
                now.update(val=got["val"], val_date=main["val_date"])
            if main:
                if main["dscr"] and 0 < main["dscr"] < 50:
                    now["dscr"] = main["dscr"]
                if share(main["occ"]):
                    now["occ"] = share(main["occ"])
                for k in ("ten1", "ten1_sf", "ten1_exp", "ten2_sf", "ten2_exp", "ten3_sf", "ten3_exp"):
                    if main[k] is not None:
                        now[k] = main[k]
        carry.update(now)  # last reported figure stays until a newer one is filed
        bal = o["bal"] if o["bal"] is not None else o["bal_sched"]
        r0, odd = rate(o["orig_rate"]), False
        if whole and bal and r0 and carry.get("dscr") and (carry.get("noi") or 0) > 0:
            pays = carry["noi"] / carry["dscr"] / (bal * whole)  # a year of payments as a share of the debt
            odd = not 0.7 * r0 < pays < 0.16  # income, coverage and debt cannot all be right
        snaps.append({"at": o["period_end"], "acc": o["accession"], "bal": bal, "status": o["status"], "maturity": o["maturity"],
                      "special": bool(o["ss_date"] and o["ss_date"] <= o["period_end"] and not (o["ss_return"] and o["ss_return"] >= o["ss_date"])),
                      "modified": o["mod_date"], "mod_code": o["mod_code"], "mod_maturity": o["mod_maturity"],
                      "clash": clash or odd, "liq": o["liq_code"], "liq_date": o["liq_date"], "loss": o["loss"], "defeased": info.get("defeased"), **carry})
    loan = {"cik": c, "asset": asset, "trust": first["trust"], "orig_date": first["orig_date"], "orig_amount": first["orig_amount"],
            "slice": first["bal_securitization"] or first["orig_amount"], "whole": whole, "rate": rate(first["orig_rate"]),
            "maturity": first["maturity"], "term": first["term"], "io": first["io"], "io_term": first["io_term"], "amort": first["amort_term"],
            "originator": first["originator"], "structure": first["structure"], "ard": first["ard"], "trust_last": trust_last,
            "sites": list(sites.values()), "snaps": snaps, **{k: info.get(k) for k in
            ("name", "type", "val0", "val0_date", "noi0", "ncf0", "dscr0", "dscr0_ncf", "sqft", "units", "built", "renovated")}, "occ0": share(info.get("occ0"))}
    loan["ending"] = ending(loan)
    return loan


def ending(loan, grace=95):
    """What the filings say about the original maturity date. None means it cannot be known yet."""
    due, snaps = loan["maturity"], loan["snaps"]
    if not due:
        return None
    limit = due + grace * DAY
    gone = next((s for s in snaps if s["liq"] in PAID | SOLD and not (s["bal"] or 0) > 1), None)
    loss = max((s["loss"] or 0 for s in snaps), default=0)
    if gone:
        when = gone["liq_date"] or gone["at"]
        if gone["liq"] in SOLD or loss > 0:
            return {"what": "sold_or_loss", "when": when, "loss": loss, "acc": gone["acc"]}
        return {"what": "paid" if when <= limit else "paid_late", "when": when, "loss": 0, "acc": gone["acc"]}
    end = snaps[-1]
    if end["at"] < loan["trust_last"] or (end["bal"] is not None and end["bal"] <= 1):
        return {"what": "left_unexplained", "when": end["at"], "loss": loss, "acc": end["acc"]}
    if loan["trust_last"] <= limit:
        return None
    what = "extended" if (end["mod_maturity"] and end["mod_maturity"] > limit) or (end["maturity"] and end["maturity"] > limit) else "still_unpaid"
    return {"what": what, "when": end["at"], "loss": loss, "acc": end["acc"]}


def gaps(loans):
    """Loans that vanish without a recorded ending while their trust carries on: which filing to read next."""
    out = collections.defaultdict(set)
    for l in loans:
        if l["ending"] and l["ending"]["what"] == "left_unexplained" and len(l["snaps"]) > 1:
            out[l["trust"]].add(l["snaps"][-1]["acc"])
    return {t: sorted(a) for t, a in out.items()}


if __name__ == "__main__":
    loans = list(load(sys.argv[1]))
    print("loans", len(loans), "trusts", len({l["cik"] for l in loans}))
    print("whole debt known", sum(l["whole"] is not None for l in loans), "split across trusts", sum((l["whole"] or 1) > 1 for l in loans))
    if len(sys.argv) > 2:
        g = gaps(loans)
        json.dump(g, open(sys.argv[2], "w"))
        print("vanished without a reason in", len(g), "trusts, after", sum(map(len, g.values())), "filings")
