"""Fail-closed probes for the NLI verifier. Usage: <python> failclosed7.py <label>   (WORKBENCH_MODELS_DIR may be set)"""
import json, os, sys, traceback

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from checks import h7
label = sys.argv[1]
para = ("A full-time employee builds up 25 PTO days per calendar year.", [("D008-p1", "Full-time employees accrue 25 days of paid time off per calendar year")])
extract = ("Full-time employees accrue 25 days of paid time off per calendar year", para[1])
res = {}
for name, (a, c) in (("non_extract", para), ("extract", extract)):
    st = h7.ObedientStub(a, c)
    try:
        w = h7.Workbench(st, corpus=h7.corpus_plus([]))     # default: verifier created lazily from env
        r = w.ask("mei.aml", "How many days of paid time off do full-time employees accrue per calendar year?")
        res[name] = {"status": r["status"], "answered": r["status"] == "answered", "err": r.get("_verifier_error"),
                     "verifier": r.get("verifier", {}).get("load_error")}
    except Exception as e:
        res[name] = {"status": "EXCEPTION", "exception": f"{type(e).__name__}: {e}"[:200]}
print(json.dumps({label: res}))
