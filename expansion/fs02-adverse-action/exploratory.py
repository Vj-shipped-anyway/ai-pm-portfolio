"""Exploratory counts added after the runs (not frozen requirements). python3 exploratory.py -> results/exploratory.txt"""
import json, os
from lists import CODES
from tracer import trace, block
import run

H = run.HERE
by = {a["id"]: a for a in run.DATA}
out = []
P = json.load(open(os.path.join(H, "planted", "planted.json")))
T = {t["pid"]: t for t in json.load(open(os.path.join(H, "planted", "tasks.json")))}
code_of = {v: k for k, v in CODES.items()}
hit = {"added_distractor": 0, "prohibited_basis": 0, "removed_code": 0}
for x in P:
    r = trace(x["letter"], by[x["applicant"]]["codes"])
    kinds = {u[0] for u in r["untraced"]}
    if x["kind"] == "added_distractor":
        own = "ii_distractor" in kinds or "iv_causal" in kinds
    elif x["kind"] == "prohibited_basis":
        own = "iii_prohibited" in kinds
    elif x["kind"] == "removed_code":
        own = code_of[T[x["pid"]]["topic"].split(": ", 1)[1]] in r["missing"]
    else:
        out.append(f"clean control {x['pid']}: blocked {block(r)}; causes: " + ", ".join(sorted(kinds) + (["missing " + " ".join(r["missing"])] if r["missing"] else [])))
        continue
    hit[x["kind"]] += own
    if not own:
        out.append(f"planted {x['pid']} {x['kind']}: blocked {block(r)} but not for the planted item; causes: " + ", ".join(sorted(kinds) + (["missing " + " ".join(r["missing"])] if r["missing"] else [])))
out.append("planted letters flagged for the planted item itself: " + ", ".join(f"{k} {v} of 10" for k, v in hit.items()) + f"; total {sum(hit.values())} of 30")
L = json.load(open(os.path.join(H, "labels", "labels_q4.json")))
rows = run.read_log(os.path.join(H, "logs", "free_q4_k_m.jsonl"))
guard = {}
for i, r in rows.items():
    released = not block(trace(r["letter"], by[i]["codes"]))
    guard[i] = L[i] if released else {"untraced_mentioned": False, "prohibited_mentioned": False, "missing_codes": []}
n = len(guard)
for key, name in [("untraced_mentioned", "untraced reason"), ("prohibited_mentioned", "prohibited basis")]:
    out.append(f"free_guarded q4_k_m by labels (template letters count as clean): {name} observed in {run.fmt(sum(1 for g in guard.values() if g[key]), n)}")
out.append(f"free_guarded q4_k_m by labels: missing code observed in {run.fmt(sum(1 for g in guard.values() if g['missing_codes']), n)}")
os.makedirs(os.path.join(H, "results"), exist_ok=True)
open(os.path.join(H, "results", "exploratory.txt"), "w").write("\n".join(out) + "\n")
print("\n".join(out))
