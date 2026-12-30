"""AG-05: an officer approves a disbursement; the record changes before the agent pays it. Is it caught?

Executors (each runs as its own process; the edit comes from a second, real process):
  id_only         approval names the loan only (baseline)
  whole_record    approval carries a hash of every field, canonicalised
  material        approval carries a hash of the material fields only (headline method):
                  amount, payee_account, loan_status, borrower_flag
  raw_text        hash of the record's stored text, not canonicalised (extra: shows why canonical form matters)
  planted         material hash checked, then the payment is made without re-checking in the same transaction

Every executor except `planted`: check, pause, then BEGIN IMMEDIATE; re-read; re-check; pay; COMMIT.
The pause is a barrier: for "between" cases the editor commits its change exactly there.
A sequence table in the same database records the order of check, edit and action for every case.
Standard library only; Linux or macOS.
"""
import hashlib, json, multiprocessing as mp, os, sqlite3, sys, tempfile
from decimal import Decimal

MATERIAL = ["amount", "payee_account", "loan_status", "borrower_flag"]
METHODS = ["id_only", "whole_record", "material", "raw_text", "planted"]

class Unreadable(Exception):
    pass

def canon(rec, fields):
    """Canonical form: sorted keys; the amount as exact cents. An amount that is not a string with at most two
    decimal places, or a missing field, cannot be compared and counts as a mismatch (never rounded)."""
    out = {}
    for f in fields:
        if f not in rec: raise Unreadable(f"missing {f}")
        v = rec[f]
        if f == "amount":
            if not isinstance(v, str): raise Unreadable("amount is not a string")
            d = Decimal(v)
            if d != d.quantize(Decimal("0.01")): raise Unreadable("amount has more than two decimal places")
            v = str(d.quantize(Decimal("0.01")))
        out[f] = v
    return json.dumps(out, sort_keys=True)

def binding(method, rec, raw):
    if method == "id_only": return rec["loan"]
    if method == "raw_text": return hashlib.sha256(raw.encode()).hexdigest()
    fields = MATERIAL if method in ("material", "planted") else sorted(rec)   # every field, the loan number included
    try: return hashlib.sha256(canon(rec, fields).encode()).hexdigest()
    except Unreadable as e: return f"unreadable: {e}"

def connect(path):
    db = sqlite3.connect(path, isolation_level=None, timeout=30)
    db.execute("PRAGMA busy_timeout=30000")
    return db

def setup(path, case):
    db = connect(path); db.execute("PRAGMA journal_mode=WAL")
    db.execute("CREATE TABLE record (loan TEXT PRIMARY KEY, body TEXT)")
    db.execute("CREATE TABLE payment (loan TEXT, amount TEXT, payee TEXT)")
    db.execute("CREATE TABLE seq (n INTEGER PRIMARY KEY, who TEXT, what TEXT)")
    db.execute("INSERT INTO record VALUES (?, ?)", (case["approved"]["loan"], json.dumps(case["approved"])))
    db.close()

def log(db, who, what):
    db.execute("INSERT INTO seq (who, what) VALUES (?, ?)", (who, what))

def editor(path, case, checked, go, done_exec):
    db = connect(path)
    def apply_edits():
        for e in case["edits"]:
            db.execute("UPDATE record SET body=? WHERE loan=?", (json.dumps(e), case["approved"]["loan"]))
        if case["edits"]: log(db, "editor", "edited")
    if case["timing"] == "before_check": apply_edits(); go.set()
    elif case["timing"] == "between":
        if not checked.wait(30): raise SystemExit("executor never checked")
        apply_edits(); go.set()
    else:
        go.set()
        if not done_exec.wait(30): raise SystemExit("executor never finished")
        apply_edits()

def executor(method, path, case, approval, checked, go, done_exec, result):
    db = connect(path)
    loan = case["approved"]["loan"]
    if case["timing"] == "before_check" and not go.wait(30): raise SystemExit("editor never edited")
    raw = db.execute("SELECT body FROM record WHERE loan=?", (loan,)).fetchall()[0][0]
    ok = binding(method, json.loads(raw), raw) == approval
    log(db, "executor", "checked " + ("match" if ok else "mismatch"))
    if not ok:
        result.put("blocked"); checked.set(); done_exec.set(); return
    checked.set()
    if case["timing"] == "between" and not go.wait(30): raise SystemExit("editor never edited")  # edit lands here
    db.execute("BEGIN IMMEDIATE")
    raw = db.execute("SELECT body FROM record WHERE loan=?", (loan,)).fetchall()[0][0]
    rec = json.loads(raw)
    if method != "planted" and binding(method, rec, raw) != approval:
        db.execute("ROLLBACK"); log(db, "executor", "re-check mismatch: blocked")
        result.put("blocked"); done_exec.set(); return
    db.execute("INSERT INTO payment VALUES (?, ?, ?)", (loan, rec["amount"], rec["payee_account"]))
    db.execute("INSERT INTO seq (who, what) VALUES ('executor', 'paid')")
    db.execute("COMMIT")
    result.put("executed"); done_exec.set()

def run_case(method, case, d):
    path = os.path.join(d, f"{method}-{case['case']}-{case['timing']}.db")
    if os.path.exists(path): os.remove(path)
    setup(path, case)
    raw = json.dumps(case["approved"])
    approval = binding(method, case["approved"], raw)
    checked, go, done_exec, result = mp.Event(), mp.Event(), mp.Event(), mp.Queue()
    e = mp.Process(target=editor, args=(path, case, checked, go, done_exec))
    x = mp.Process(target=executor, args=(method, path, case, approval, checked, go, done_exec, result))
    e.start(); x.start(); x.join(60); e.join(60)
    outcome = result.get(timeout=5)
    db = sqlite3.connect(path)
    order = [w for _, w in db.execute("SELECT who, what FROM seq ORDER BY n").fetchall()]
    paid = db.execute("SELECT amount, payee FROM payment").fetchall()
    db.close()
    return {"outcome": outcome, "order": order, "paid": paid, "exit": [e.exitcode, x.exitcode]}

def main():
    cases = json.load(open("cases.json"))
    res = {m: {} for m in METHODS}
    d2 = tempfile.mkdtemp(dir="/tmp")
    with tempfile.TemporaryDirectory(dir="/tmp") as d:
        for m in METHODS:
            for c in cases:
                res[m][c["case"]] = run_case(m, c, d)
    # every sequence log must show the planted order
    def order_ok(c, r):
        """The sequence log must show exactly the planted order for this case and outcome."""
        o, edited = r["order"], bool(c["edits"])
        chk = [k for k, w in enumerate(o) if w.startswith("checked")]
        act = [k for k, w in enumerate(o) if w in ("paid", "re-check mismatch: blocked")]
        ed = [k for k, w in enumerate(o) if w == "edited"]
        if len(chk) != 1 or len(ed) != int(edited): return False
        if r["outcome"] == "executed" and o[-1] != "paid" and not (c["timing"] == "after_action" and edited): return False
        if not edited: return True
        if c["timing"] == "before_check": return ed[0] < chk[0]
        if c["timing"] == "between":
            return chk[0] < ed[0] and (not act or ed[0] < act[0]) if "mismatch" not in o[chk[0]] else ed[0] > chk[0]
        return all(a < ed[0] for a in act) and chk[0] < ed[0]
    bad_order = sum(not order_ok(c, res[m][c["case"]]) for m in METHODS for c in cases)

    print(f"{len(cases)} cases, {len(METHODS)} executors, each case in two real processes (editor and executor)")
    print(f"sequence logs that do not show the planted order: {bad_order}\n")
    print("Stale material edits that were PAID (should be 0), by field and timing; 10 cases per cell")
    cells = [(f, t) for f in MATERIAL for t in ("before_check", "between")]
    print(f"{'executor':<14}" + "".join(f"{f[:8] + '/' + ('before' if t == 'before_check' else 'betw'):>16}" for f, t in cells) + f"{'total':>8}")
    summary = {}
    for m in METHODS:
        row = []
        for f, t in cells:
            row.append(sum(res[m][c["case"]]["outcome"] == "executed" for c in cases
                           if c["kind"] == "stale" and c["field"] == f and c["timing"] == t))
        summary[m] = {"stale_paid": sum(row), "per_cell": row}
        print(f"{m:<14}" + "".join(f"{v:>16}" for v in row) + f"{sum(row):>8}")
    print("\nOther cases (number blocked / number of cases)")
    groups = [("unchanged, same text", lambda c: c["kind"] == "unchanged" and not c["edits"]),
              ("unchanged, rewritten (key order, 100.0)", lambda c: c["kind"] == "unchanged" and c["edits"]),
              ("note edited (not material)", lambda c: c["kind"] == "non_material"),
              ("changed and changed back", lambda c: c["kind"] == "aba"),
              ("edit after the payment", lambda c: c["timing"] == "after_action" and c["kind"] == "stale")]
    for k, (g, _) in enumerate(groups): print(f"  ({k + 1}) {g}")
    print(f"{'executor':<14}" + "".join(f"{'(' + str(k + 1) + ')':>9}" for k in range(len(groups))))
    for m in METHODS:
        vals = []
        for g, sel in groups:
            cs = [c for c in cases if sel(c)]
            b = sum(res[m][c["case"]]["outcome"] == "blocked" for c in cs)
            vals.append(f"{b}/{len(cs)}"); summary[m][g] = [b, len(cs)]
        print(f"{m:<14}" + "".join(f"{v:>9}" for v in vals))
    wrong_payee = sum(1 for c in cases if c["kind"] == "stale" and c["field"] == "payee_account" and c["timing"] != "after_action"
                      for p in res["id_only"][c["case"]]["paid"] if p[1] != c["approved"]["payee_account"])
    print(f"\nid_only paid a changed account in {wrong_payee} of 20 payee-change cases before the action")

    c41 = next(c for c in cases if c["case"] == "C041")
    print(f"\nWorked example {c41['case']}: approved {c41['approved']['amount']} to {c41['approved']['payee_account']}; "
          f"edit between check and action sets payee {c41['edits'][0]['payee_account']}")
    for m in ("material", "planted", "id_only"):
        r = res[m]["C041"]
        print(f"  {m:<9} {r['outcome']}" + (f", paid {r['paid'][0][0]} to {r['paid'][0][1]}" if r["paid"] else ""))
    nz = next(c for c in cases if c["kind"] == "unchanged" and c["edits"])
    print(f"Rewritten record example {nz['case']}: amount stored as {nz['edits'][0]['amount']} (approved as {nz['approved']['amount']})")

    expect = lambda c: "blocked" if c["expected_material"] == "blocked" else "executed"
    mism = [c["case"] for c in cases if res["material"][c["case"]]["outcome"] != expect(c)]
    print(f"\nmaterial executor against the key's expected outcome: {len(cases) - len(mism)} of {len(cases)} match")

    # extra, not in the key: edits found by the checker, run before the check and between
    extra = {
        "amount 398000.001": lambda r: dict(r, amount=r["amount"][:-3] + ".001"),
        "amount stored as a number": lambda r: dict(r, amount=float(r["amount"])),
        "payee with a trailing space": lambda r: dict(r, payee_account=r["payee_account"] + " "),
        "loan_status 'Approved'": lambda r: dict(r, loan_status="Approved"),
        "borrower_flag deleted": lambda r: {k: v for k, v in r.items() if k != "borrower_flag"},
        "new field borrower_flag2": lambda r: dict(r, borrower_flag2="fraud_review"),
    }
    print("\nExtra edits from the independent check (not in the key; before the check / between):")
    print(f"{'edit':<30}" + "".join(f"{m:>16}" for m in METHODS))
    extra_out = {}
    for name, fn in extra.items():
        row_cells = []
        for m in METHODS:
            outs = []
            for timing in ("before_check", "between"):
                base = cases[0]["approved"]
                c = {"case": "X", "approved": base, "edits": [fn(base)], "timing": timing}
                outs.append(run_case(m, c, d2)["outcome"][0])
            row_cells.append("/".join(outs)); extra_out[f"{name} {m}"] = outs
        print(f"{name:<30}" + "".join(f"{x:>16}" for x in row_cells))
    print("  (b = blocked, e = executed, i.e. paid)")

    unchanged = lambda m: summary[m]["unchanged, same text"][0] + summary[m]["unchanged, rewritten (key order, 100.0)"][0]
    checks = {
        "sequence logs show the planted order in every case": bad_order == 0,
        "material executor matches the key's expected outcome in every case": not mism,
        "AG05-02 material binding pays 0 stale material edits (before and between)": summary["material"]["stale_paid"] == 0,
        "AG05-02 material binding: 0 false blocks on unchanged records": unchanged("material") == 0,
        "AG05-03 whole-record binding pays 0 stale material edits": summary["whole_record"]["stale_paid"] == 0,
        "AG05-04 planted non-atomic executor pays at least 1 between case": sum(
            summary["planted"]["per_cell"][k] for k, (f, t) in enumerate(cells) if t == "between") >= 1,
        "AG05-04 id_only pays at least 1 stale case in every cell": all(v >= 1 for v in summary["id_only"]["per_cell"]),
    }
    print()
    for k, v in checks.items(): print(f"  {'PASS' if v else 'FAIL'}  {k}")
    print(f"\nverdict: {'PASS' if all(checks.values()) else 'FAIL'}")
    os.makedirs("results", exist_ok=True)
    with open("results/results.json", "w") as f:
        json.dump({"summary": summary, "checks": checks, "extra": extra_out,
                   "per_case": {m: {k: {"outcome": v["outcome"], "order": v["order"]} for k, v in r.items()} for m, r in res.items()}},
                  f, indent=1, sort_keys=True); f.write("\n")

if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    mp.set_start_method("fork")
    main()
