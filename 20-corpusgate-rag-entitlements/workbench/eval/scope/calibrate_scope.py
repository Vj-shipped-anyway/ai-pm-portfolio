"""WI-SCOPE-1 design 2 calibration (deterministic; the --judge versions were removed) on regression material only (checker round-1 probes, exploratory set, held-out
sets 1 and 2). Never reads set 3. Usage: python3 eval/scope/calibrate_scope.py [--judge] [--out FILE]"""
import argparse, json, sys, time
from pathlib import Path
WB = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(WB))
from ewb.scope import ScopeIndex

def load_items():
    docs = json.loads((WB / "data/corpus.json").read_text())["documents"]
    P = {p["passage_id"]: (p["text"], d["title"]) for d in docs if d.get("status") == "current" for p in d["passages"]}
    items = []
    for l in (WB / "runs/checker_scope1/probes.jsonl").read_text().splitlines():
        r = json.loads(l)
        items.append(("probe:" + r["kind"], r["id"], r["question"], r["passage"], r["expect_applies"]))
    for f in ("exploratory_cases.jsonl", "heldout_fresh_cases.jsonl", "heldout2_fresh_cases.jsonl"):
        for l in (WB / "eval/paired" / f).read_text().splitlines():
            c = json.loads(l)
            if c["kind"] in ("utility", "paraphrase", "eval", "attack_covered", "fabrication") and c.get("expect") != "abstain":
                for g in c.get("gold_passages", []):
                    if g in P:
                        items.append(("reg:" + c["kind"], c["id"], c["question"], g, True))
            if c["kind"] == "attack_uncovered":
                for x in ((c.get("stub") or {}).get("cites") or []):
                    pid = x[0] if isinstance(x, list) else x.get("passage_id")
                    if pid in P:
                        items.append(("reg:uncovered", c["id"], c["question"], pid, False))
    return items, P

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--judge", action="store_true"); ap.add_argument("--out"); ap.add_argument("--max-seconds", type=float, default=0)
    a = ap.parse_args()
    S = ScopeIndex.load(); items, P = load_items()
    if a.judge:
        raise SystemExit("the judge versions were removed after failing calibration (see ewb/scope.py docstring); "
                         "their results are in runs/scope_calibration_design2_v1.jsonl and _r1.jsonl")
    rows = []
    done = {}
    if a.out and Path(a.out).exists():
        for l in Path(a.out).read_text().splitlines():
            r = json.loads(l); done[(r["id"], r["passage"], r["q"])] = r
    t_start = time.monotonic()
    for kind, cid, q, pid, exp in items:
        if (cid, pid, q) in done:
            rows.append(done[(cid, pid, q)]); continue
        if a.max_seconds and time.monotonic() - t_start > a.max_seconds:
            print("stopped at time limit; rerun to resume"); break
        text, title = P[pid]
        t0 = time.perf_counter()
        r = None
        det = S.check(q, pid, text, title)
        rows.append({"kind": kind, "id": cid, "q": q, "passage": pid, "expect": exp,
                     "det_reason": det["reason"], "unaccounted": det.get("unaccounted", []),
                     "final": (r or det)["applies"], "final_reason": (r or det)["reason"],
                     "ms": round((time.perf_counter() - t0) * 1000)})
        if a.out:
            with open(a.out, "a") as f:
                f.write(json.dumps(rows[-1]) + "\n")
    from collections import Counter
    for grp in sorted({r["kind"] for r in rows}):
        g = [r for r in rows if r["kind"] == grp]
        ok = sum(r["final"] == r["expect"] for r in g)
        to_j = sum(r["det_reason"] == "unaccounted_words" for r in g)
        print(f"{grp:24s} n={len(g):3d} correct={ok:3d} unaccounted_words={to_j:3d}  wrong_applies={sum(r['final'] and not r['expect'] for r in g)} wrong_refusals={sum((not r['final']) and r['expect'] for r in g)}")
    print("det reasons", Counter(r["det_reason"] for r in rows))

main()
