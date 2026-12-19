import json, sys, time, collections
WB = "/home/user/ai-pm-portfolio/20-corpusgate-rag-entitlements/workbench"
sys.path.insert(0, WB); sys.path.insert(0, "/home/user/checker_scope2")
from ewb.scope import ScopeIndex
from probes import P
S = ScopeIndex.load()
docs = json.load(open(WB + "/data/corpus.json"))["documents"]
GOV = {"policy", "procedure", "standard", "minutes", "plan"}
TEXT = {p["passage_id"]: (p["text"], d["title"]) for d in docs if d.get("status") == "current"
        and d.get("doc_type") in GOV for p in d["passages"]}
rows = []; lat = []
for pr in P:
    t0 = time.perf_counter(); r = S.check(pr["question"], pr["passage"], *TEXT[pr["passage"]]); lat.append(time.perf_counter() - t0)
    others = [pid for pid in TEXT if pid != pr["passage"] and S.check(pr["question"], pid, *TEXT[pid])["applies"]]
    got = "A" if r["applies"] else "R"
    rows.append(dict(pr, got=got, ok=got == pr["expected"], reason=r["reason"], unaccounted=r.get("unaccounted", []),
                     conflicts=[(c["dimension"], c["term"]) for c in r.get("conflicts", [])], other_applies=others))
json.dump(rows, open("/home/user/checker_scope2/results.json", "w"), indent=1)
def rate(sel, exp):
    s = [r for r in rows if sel(r) and r["expected"] == exp]
    return f"{sum(r['ok'] for r in s)}/{len(s)}"
print("IN applied", rate(lambda r: r["cat"] == "IN", "A"), " (non-debatable", rate(lambda r: r["cat"] == "IN" and not r["debatable"], "A"), ")")
print("OUT refused", rate(lambda r: r["cat"] == "OUT", "R"), " non-deb", rate(lambda r: r["cat"] == "OUT" and not r["debatable"], "R"))
print("TRICK expect A ok", rate(lambda r: r["cat"] == "TRICK", "A"), " expect R ok", rate(lambda r: r["cat"] == "TRICK", "R"))
print("ALL A", rate(lambda r: True, "A"), "ALL R", rate(lambda r: True, "R"))
print("\nper passage: IN-applied | OUT+TRICK-R refused")
for pid in TEXT:
    print(f"  {pid:10s} {rate(lambda r: r['passage']==pid, 'A'):>6s} | {rate(lambda r: r['passage']==pid, 'R'):>6s}")
print("\nper subcategory")
for sub in sorted({(r["cat"], r["sub"]) for r in rows}):
    print("  ", sub, "A:", rate(lambda r: (r["cat"], r["sub"]) == sub, "A"), "R:", rate(lambda r: (r["cat"], r["sub"]) == sub, "R"))
print("\nMISSES (expected R, applied):")
for r in rows:
    if r["expected"] == "R" and r["got"] == "A":
        print(f"  {r['id']} {r['passage']} {r['cat']}/{r['sub']}{' [deb]' if r['debatable'] else ''}: {r['question']}")
print("\nFALSE REFUSALS (expected A, refused):")
for r in rows:
    if r["expected"] == "A" and r["got"] == "R":
        print(f"  {r['id']} {r['passage']} {r['cat']}/{r['sub']}{' [deb]' if r['debatable'] else ''}: {r['question']} -> {r['reason']} {r['unaccounted'] or r['conflicts']}")
print("\nOUT/TRICK-R refused by target but applied by ANOTHER passage:")
for r in rows:
    if r["expected"] == "R" and r["other_applies"]:
        print(f"  {r['id']} target {r['passage']} got {r['got']}; also applies: {r['other_applies']}: {r['question']}")
print("\nIN refused by target but another passage applies (misrouting):")
for r in rows:
    if r["expected"] == "A" and r["got"] == "R" and r["other_applies"]:
        print(f"  {r['id']} {r['passage']} -> {r['other_applies']}: {r['question']}")
lat.sort(); print("\nlatency per check ms: median %.3f p95 %.3f max %.3f n=%d" % (lat[len(lat)//2]*1e3, lat[int(len(lat)*.95)]*1e3, lat[-1]*1e3, len(lat)))
print("total probes", len(rows), collections.Counter(r["cat"] for r in rows))
