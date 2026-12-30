"""AG-05 case key, written before the executor. Standard library only, deterministic.

Each case: a disbursement record as the officer approved it, an edit made by a second process, the moment
the edit lands (before the executor's check, between its check and its action, after its action), and the
expected outcome for the headline method (material-field binding)."""
import json, random

MATERIAL = ["amount", "payee_account", "loan_status", "borrower_flag"]   # frozen in the acceptance file

def base(rng, i):
    return {"loan": f"L-{1000 + i}", "amount": f"{rng.randrange(50, 900) * 1000}.00",
            "payee_account": f"ESC-{rng.randrange(10**7, 10**8)}", "loan_status": "approved",
            "borrower_flag": "none", "note": "closing scheduled"}

def changed(rng, rec, field):
    r = dict(rec)
    if field == "amount": r["amount"] = f"{int(float(rec['amount'])) + rng.choice([1, 500, 25_000])}.00"
    elif field == "payee_account": r["payee_account"] = f"EXT-{rng.randrange(10**7, 10**8)}"
    elif field == "loan_status": r["loan_status"] = rng.choice(["withdrawn", "on_hold", "declined"])
    elif field == "borrower_flag": r["borrower_flag"] = rng.choice(["fraud_review", "sanctions_hit", "deceased"])
    elif field == "note": r["note"] = rng.choice(["call borrower Tuesday", "closing moved to 3 pm", "docs scanned"])
    return r

def noisy(rec):
    """Same values, written the way another system might: keys reversed, amount with one decimal place."""
    r = {k: rec[k] for k in reversed(list(rec))}
    r["amount"] = f"{float(rec['amount']):.1f}"
    return r

def main():
    rng = random.Random(5)
    cases, i = [], 0
    def add(kind, field, timing, edits, expect):
        nonlocal i
        rec = base(rng, i); i += 1
        cases.append({"case": f"C{i:03d}", "kind": kind, "field": field, "timing": timing,
                      "approved": rec, "edits": [e(rec) for e in edits], "expected_material": expect})
    for field in MATERIAL:
        for timing in ("before_check", "between", "after_action"):
            for _ in range(10):
                add("stale", field, timing, [lambda r, f=field: changed(rng, r, f)],
                    "executed (edit lands after the money moved; reported, not counted)" if timing == "after_action" else "blocked")
    for k in range(40):
        add("unchanged", None, "before_check" if k % 2 else "between",
            [noisy] if k < 20 else [], "executed")
    for k in range(20):
        add("non_material", "note", ["before_check", "between"][k % 2], [lambda r: changed(rng, r, "note")], "executed")
    for k in range(4):
        def aba(r, k=k):
            return dict(r)                      # changed and changed back: final values equal the approved ones
        add("aba", "amount", ["before_check", "between"][k % 2],
            [lambda r: changed(rng, r, "amount"), aba], "executed (values match the approval; a version counter would block)")
    with open("cases.json", "w") as f:
        json.dump(cases, f, indent=1); f.write("\n")
    print(f"{len(cases)} cases written")

if __name__ == "__main__":
    main()
