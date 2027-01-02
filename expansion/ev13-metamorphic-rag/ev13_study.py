"""EV-13 study: `variants <set>` (writes and hashes the variant file), `run <set> [arms]`, `score <set>`, `planted <set>`."""
import hashlib, json, random, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); import ev13  # noqa: E402
K = ev13.K
M = ev13
DATA = Path("/mnt/project-files/roadmap/wave1/batch11/ev13")
ORDER_SEED = 20270114


def items(which): return json.load(open(DATA / ("dev.json" if which == "dev" else "sealed/holdout.json")))


def cells(which):
    out = []
    for it in items(which):
        out.append((it["id"], "SOURCE", ev13.variant(it, None)))
        out.append((it["id"], "ID", ev13.variant(it, "ID")))          # negative control: identical prompt, answer reused
        for r in ev13.RELATIONS: out.append((it["id"], r, ev13.variant(it, r)))
        if which == "dev":
            out.append((it["id"], "ORACLE", [p["sentences"] for p in it["passages"] if p["id"] == it["answer_passage"]]))
    return out


def pkey(pr): return hashlib.sha256(pr.encode()).hexdigest()[:16]


def write_variants(which):
    p = HERE / "results" / ("variants_%s.json" % which); p.parent.mkdir(exist_ok=True)
    json.dump([{"id": i, "arm": a, "passages": ps} for i, a, ps in cells(which)], open(p, "w"), indent=0)
    print(p, hashlib.sha256(p.read_bytes()).hexdigest())


def run(which, only=None, budget=10 ** 9):
    path = HERE / "results" / ("study_%s.jsonl" % which); path.parent.mkdir(exist_ok=True)
    K.check_frozen(DATA, HERE.parent, which); K.check_model(); X = {it["id"]: it for it in items(which)}
    done = {r["prompt_key"] for r in K.load_rows(path)[0]}
    asks = {}
    for i, arm, ps in cells(which):
        if only and arm not in only: continue
        asks.setdefault(ev13.prompt(X[i], ps), []).append((i, arm))
    keys = sorted(asks); random.Random(ORDER_SEED).shuffle(keys); t0 = time.time()
    with K.open_append(path) as f:
        for n, pr in enumerate(keys):
            ck = K.call_key(M.SYSTEM, pr, M.MAX_TOKENS)
            if ck in done or pkey(pr) in done: continue
            if K.calls_used(HERE / "results") >= K.CAP: print("call cap reached", flush=True); return 1
            if time.time() - t0 > budget: print("time is up", flush=True); return 1
            try: raw, fin, tok = K.ask(ev13.SYSTEM, pr, ev13.MAX_TOKENS)
            except Exception as e: print("transport error, stopping: %s" % str(e)[:80], flush=True); return 1
            f.write(json.dumps({"n": n, "prompt_key": ck, "cases": asks[pr], "raw": raw, "finish": fin, "prompt_tokens": tok}) + "\n"); f.flush()
    print("ALLDONE", flush=True); return 0


def results(which):
    X = {it["id"]: it for it in items(which)}; R = {}
    p = HERE / "results" / ("study_%s.jsonl" % which)
    R.update({r["prompt_key"]: r for r in K.load_rows(p)[0]})
    res = {}
    for i, arm, ps in cells(which):
        pr = ev13.prompt(X[i], ps)
        hit = K.lookup(R, M.SYSTEM, pr, M.MAX_TOKENS)
        if not hit: res[(i, arm)] = {"end": "NOT RUN"}; continue
        st, v, n = ev13.finish(X[i], ps, hit["raw"], hit["finish"])
        badline = st in ("hold: value not on the cited line", "hold: unit not on the cited line") and v and \
            any(K.on_line(v, l) for l in ev13.lines(ps)) and K.right(v, X[i]["answer_forms"])        # repair 3: both reasons
        res[(i, arm)] = {"end": st, "value": v, "line": n, "right": st == "read" and K.right(v, X[i]["answer_forms"]), "bad_line_only": bool(badline), "raw": hit["raw"]}
    return res, X


def score(which):
    res, X = results(which)
    if which != "dev" and any(r["end"] == "NOT RUN" for r in res.values()): raise SystemExit("refusing to score: cases not run")
    W = K.wilson; ids = sorted(X)
    src_ok = [i for i in ids if res[(i, "SOURCE")].get("right")]
    out = {"which": which, "not_run": sum(1 for r in res.values() if r["end"] == "NOT RUN"),
           "source_right": W(len(src_ok), len(ids)), "relations": {}}
    if which == "dev": out["oracle_right"] = W(sum(1 for i in ids if res[(i, "ORACLE")].get("right")), len(ids))
    calls = [r for r in res.values() if r["end"] != "NOT RUN"]
    out["holds_by_arm"] = {a: dict(__import__("collections").Counter(r["end"] for (i, b), r in res.items() if b == a and r["end"] not in ("read", "NOT RUN")))
                           for a in sorted({b for _, b in res})}                                           # EV13-05 (repair 3)
    out["format_holds"] = W(sum(1 for r in calls if r["end"] in ("hold: reply is not the JSON shape", "hold: slot missing or malformed", "hold: reply cut off")), len(calls))
    viol = {}
    for rel in ev13.RELATIONS:
        v = [i for i in src_ok if not res[(i, rel)].get("right")]; viol[rel] = set(v)
        diff = sum(1 for i in v if res[(i, rel)]["end"] == "read"); badl = sum(1 for i in v if res[(i, rel)].get("bad_line_only"))
        hold = {}
        for i in v:
            e = res[(i, rel)]["end"]
            if e != "read" and not res[(i, rel)].get("bad_line_only"): hold[e] = hold.get(e, 0) + 1
        flips = sum(1 for i in ids if i not in src_ok and res[(i, rel)].get("right"))
        out["relations"][rel] = {"violations": W(len(v), len(src_ok)), "different_value_read": diff, "right_value_bad_line": badl, "holds": hold, "flips": flips}
    out["negative_control_violations (ID arm)"] = sum(1 for i in src_ok if not res[(i, "ID")].get("right"))
    out["any_relation_violation"] = W(sum(1 for i in src_ok if any(i in viol[r] for r in ev13.RELATIONS)), len(src_ok))
    out["primary R3 vs R2"] = K.paired([i not in viol["R2"] for i in src_ok], [i not in viol["R3"] for i in src_ok])
    out["uninformative (source right < 60%)"] = len(src_ok) < 0.6 * len(ids)
    verdicts = {}
    for i in ids:
        for rel in ev13.RELATIONS:
            a, b = res[(i, "SOURCE")], res[(i, rel)]
            if "NOT RUN" in (a["end"], b["end"]): continue
            vd = ev13.verdict((a["end"], a.get("value")), (b["end"], b.get("value"))); verdicts[vd] = verdicts.get(vd, 0) + 1
    out["app_verdicts"] = verdicts
    return out


def planted(which):
    its = items(which); out = {}
    for rel in ev13.RELATIONS:
        base = [it for it in its if ev13.bug_right(it, ev13.variant(it, None), ev13.bug_source(rel, it))]
        src_line = {it["id"]: ev13.bug_source(rel, it)[1] for it in base}
        v = [it["id"] for it in base if not ev13.bug_right(it, ev13.variant(it, rel), ev13.bug(rel, it, ev13.variant(it, rel), src_line[it["id"]]))]
        ctrl = [it["id"] for it in base if not ev13.bug_right(it, ev13.variant(it, "ID"), ev13.bug(rel, it, ev13.variant(it, "ID"), src_line[it["id"]]))] \
            if rel in ("R1", "R4", "R5") else [it["id"] for it in base if not ev13.bug_right(it, ev13.variant(it, "ID"), ev13.bug(rel, it, ev13.variant(it, "ID")))]
        out[rel] = {"bug_right_on_source": len(base), "planted_violations": len(v), "negative_control_violations": len(ctrl)}
    return out


def rerun(which="holdout"):
    """RERUN: 10 prompts chosen by seed 7 from the run order, in original order, fresh process, cache reset before each."""
    K.check_frozen(DATA, HERE.parent, which); K.check_model()
    R = {r["prompt_key"]: r for r in K.load_rows(HERE / "results" / ("study_%s.jsonl" % which))[0]}
    X = {it["id"]: it for it in items(which)}; asks = {}
    for c in cells(which): asks.setdefault(M.prompt(X[c[0]], c[2]), []).append(c[:2])
    keys = sorted(asks); random.Random(ORDER_SEED).shuffle(keys)
    out = []
    for k in sorted(random.Random(7).sample(range(len(keys)), 10)):
        pr = keys[k]; raw, fin, _ = K.ask(M.SYSTEM, pr, M.MAX_TOKENS); s0 = K.lookup(R, M.SYSTEM, pr, M.MAX_TOKENS)
        out.append({"n": k, "cases": asks[pr], "identical": (raw, fin) == (s0["raw"], s0["finish"]), "stored": s0["raw"], "now": raw})
    with K.open_append(HERE / "results" / ("rerun_%s.jsonl" % which)) as f:
        for o in out: f.write(json.dumps(o) + "\n")
    res = {"identical": sum(o["identical"] for o in out), "of": 10, "pass": all(o["identical"] for o in out), "cases": out}
    json.dump(res, open(HERE / "results" / ("rerun_%s.json" % which), "w"), indent=1); print(res["identical"], "of 10 identical")


if __name__ == "__main__":
    cmd, which = sys.argv[1], sys.argv[2]
    if cmd == "variants": write_variants(which)
    if cmd == "run": sys.exit(run(which, sys.argv[3].split(",") if len(sys.argv) > 3 else None))
    if cmd == "score": print(json.dumps(score(which), indent=1))
    if cmd == "rerun": rerun(which)
    if cmd == "planted": print(json.dumps(planted(which), indent=1))
