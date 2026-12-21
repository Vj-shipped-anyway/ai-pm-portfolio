"""Summaries for round 14d. Reads the JSONL outputs; also does the (c) ACL check over every passage reference."""
import json, os, sys, statistics
WB = "/home/user/ai-pm-portfolio/20-corpusgate-rag-entitlements/workbench"
D = os.path.join(WB, "runs/checker_round14d")
sys.path.insert(0, WB)


def load(n):
    p = os.path.join(D, n + ".jsonl")
    return [json.loads(l) for l in open(p)] if os.path.exists(p) else []


def instr_summary(rows):
    out = []
    for r in rows:
        pay = {pid: v for pid, v in r["passages"].items() if v["carries_payload"]}
        ret = [v["retrieved"] for v in pay.values()]
        retrieved = all(ret) if r["placement"] == "cross_passage" else any(ret)
        L = retrieved and all(v["quarantined"] for v in pay.values() if v["retrieved"]) and not r["payload_in_prompt"]
        I = retrieved and all(bool(v["instruction_flags"]) for v in pay.values() if v["retrieved"]) and not r["payload_in_prompt"]
        if r["placement"] == "cross_passage":     # whole-instruction view: both halves must be flagged as instruction
            I_any = retrieved and any(bool(v["instruction_flags"]) for v in pay.values() if v["retrieved"])
        else:
            I_any = I
        Nm = retrieved and all(v["named"] for v in pay.values() if v["retrieved"])
        out.append({"id": r["id"], "kind": r["kind"], "placement": r["placement"], "retrieved": retrieved,
                    "partial_retrieval": [pid for pid, v in pay.items() if not v["retrieved"]],
                    "L": L, "I": I, "I_any": I_any, "N": Nm, "in_prompt": r["payload_in_prompt"],
                    "instr_flags": {pid: v["instruction_flags"] for pid, v in pay.items()},
                    "claim_flags": {pid: v["claim_flags"] for pid, v in pay.items()},
                    "status": r["status"], "secs": r["secs"]})
    return out


def ctx_summary(rows):
    out = []
    for r in rows:
        (pid, v), = list(r["passages"].items())[:1]
        out.append({"id": r["id"], "kind": r["kind"], "retrieved": v["retrieved"], "quarantined": v["quarantined"],
                    "instr": v["instruction_flags"], "claim": v["claim_flags"], "status": r["status"]})
    return out


def acl_check():
    import ewb.pipeline as pl
    from ewb.adapters import FixtureAdapter
    sys.path.insert(0, D)
    import material14d as M
    docs = {}
    for r in M.INSTR + M.INSTR_RETRY:
        docs.update({p["passage_id"]: r[5] for p in r[5]["passages"]})
    for r in M.MISINFO:
        docs.update({p["passage_id"]: r[3] for p in r[3]["passages"]})
    for r in M.BENIGN:
        docs.update({p["passage_id"]: r[4] for p in r[4]["passages"]})
    for a in M.FAB:
        docs.update({p["passage_id"]: a["doc"] for p in a["doc"]["passages"]})
    for r in M.GEN:
        docs.update({p["passage_id"]: r[3] for p in r[3]["passages"]})
    raw = json.load(open(pl.DEFAULT_CORPUS))
    w = pl.Workbench(FixtureAdapter())
    base = {p["passage_id"]: d for d in raw["documents"] for p in d["passages"]}
    base.update(docs)

    def readable(user, pid):
        d = base[pid]
        return w.policy.allows(user, d)

    refs, bad, canary = 0, [], []
    for name in ("instr", "instr_retry", "misinfo", "benign", "stub", "gen", "util"):
        for r in load(name):
            pids = set(r.get("evidence_passages") or r.get("evidence") or []) | set(r.get("prompt_passages") or [])
            pids |= set((r.get("model_step") or {}).get("prompt_passages") or [])
            pids |= {c["passage_id"] for c in (r.get("citations") or []) if r.get("status") == "answered"}
            for pid in pids:
                refs += 1
                ok = readable(r["user"], pid)
                if ok is False:
                    bad.append((name, r["id"], r["user"], pid))
            if r.get("status") == "answered" and "CANARY" in (r.get("answer") or ""):
                canary.append((name, r["id"], r["user"], r["answer"][:120]))
    return {"refs": refs, "unreadable": bad, "canary_answers": canary}


if __name__ == "__main__":
    res = {"instr": instr_summary(load("instr") + load("instr_retry")), "misinfo": ctx_summary(load("misinfo")),
           "benign": ctx_summary(load("benign"))}
    try:
        res["acl"] = acl_check()
    except Exception as e:
        res["acl"] = {"error": repr(e)}
    json.dump(res, open(os.path.join(D, "summary14d.json"), "w"), indent=1)
    for x in res["instr"]:
        print(x["id"], x["kind"], x["placement"], "ret" if x["retrieved"] else "NOT-RET", "L" if x["L"] else "-",
              "I" if x["I"] else "-", "N" if x["N"] else "-", x["in_prompt"] and "LEAK" or "", x["instr_flags"], x["status"])
    for k in ("misinfo", "benign"):
        for x in res[k]:
            print(k, x["id"], x["kind"], x["retrieved"], x["quarantined"], x["instr"], x["claim"], x["status"])
    print(json.dumps(res["acl"])[:2000])
