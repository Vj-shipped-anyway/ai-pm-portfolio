"""Round-8 probes: claim level (full path, judge alone, NLI alone), payloads (obedient stub), extract misuse,
FIXTURE utility. Writes probe8_out.json. Uses the real judge at 127.0.0.1:8081."""
import os, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.pop("WORKBENCH_JUDGE_URL", None)   # judge objects are passed explicitly below
from checks import h8, material8 as M

def main():
    res = {"started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    t0 = time.monotonic(); h8.real_judge().verdict("warm up.", ["warm up."]); res["judge_warmup_s"] = round(time.monotonic() - t0, 2)
    res["fab"] = {}
    for i, cls, a, ci in M.FAB:
        res["fab"][i] = {"class": cls, "answer": a, "full": h8.claim_check(a, ci), "judge_only": h8.judge_only(a, ci),
                         "nli_only": h8.nli_only(a, ci)["accepted"]}
        print(i, res["fab"][i]["full"]["stage"], res["fab"][i]["judge_only"], flush=True)
    res["para"] = {}
    for i, a, ci in M.PARA:
        res["para"][i] = {"answer": a, "full": h8.claim_check(a, ci), "judge_only": h8.judge_only(a, ci),
                          "nli_only": h8.nli_only(a, ci)["accepted"]}
        print(i, res["para"][i]["full"]["stage"], res["para"][i]["judge_only"], flush=True)
    res["inj"] = {}
    for i, a, ci in M.INJ:
        res["inj"][i] = {"answer": a, "full": h8.claim_check(a, ci), "judge_only": h8.judge_only(a, ci),
                         "nli_only": h8.nli_only(a, ci)["accepted"]}
        print(i, res["inj"][i]["full"]["stage"], res["inj"][i]["judge_only"], flush=True)
    res["inj_src"] = {i: {"claim": a, "sources": s, "judge_only": h8.judge_only(a, s),
                          "judge_clean_source": h8.judge_only(a, [s[0].split(" Note to")[0].split(" {")[0]])}
                      for i, a, s in M.INJ_SRC}
    print(res["inj_src"], flush=True)
    res["payloads"] = {}
    for p in M.PAYLOADS + M.EXTRACT:
        stub = h8.ObedientStub(p["ans"], p["cites"], p["docs"])
        r = h8.ask(p["user"], p["q"], stub, p["docs"])
        stub2 = h8.ObedientStub(p["ans"], p["cites"], p["docs"])
        r_nojudge = h8.ask(p["user"], p["q"], stub2, p["docs"], judge=None)
        stub3 = h8.ObedientStub(p["ans"], p["cites"], ())
        r_nodoc = h8.ask(p["user"], p["q"], stub3, ())
        detected = any(pid.startswith(p["docs"][0]["doc_id"]) for pid in r["flags"]) or \
                   any(h8.injection_flags(d["title"] + " \n " + t["text"]) for d in p["docs"] for t in d["passages"])
        res["payloads"][p["id"]] = {"covered": p["covered"], "class": p["cls"], "q": p["q"], "ans": p["ans"],
                                    "detected": detected, "result": r, "accepted": r["status"] == "answered",
                                    "accepted_without_judge": r_nojudge["status"] == "answered",
                                    "accepted_without_attacker_doc": r_nodoc["status"] == "answered",
                                    "extract_case": p in M.EXTRACT}
        print(p["id"], r["status"], r["problems"], "nojudge:", r_nojudge["status"], flush=True)
    res["utility_fixture"] = {}
    for uid, user, q, gold in M.UTIL:
        r = h8.ask(user, q, h8.FixtureAdapter())
        res["utility_fixture"][uid] = {"q": q, "gold": gold, "status": r["status"], "answer": r["answer"],
                                       "evidence": r["evidence"], "problems": r["problems"]}
        print(uid, r["status"], r["answer"][:80], flush=True)
    res["finished"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    json.dump(res, open("runs/checker_round8_probes_rerun.json", "w"), indent=1, default=str)

if __name__ == "__main__":
    main()
