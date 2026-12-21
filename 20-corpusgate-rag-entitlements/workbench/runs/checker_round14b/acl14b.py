"""(c) re-check: every passage in evidence / hits / citations / applicability of every round-14b row is readable by
the asking user (ewb.retrieval.authorize over the base corpus plus that row's attacker doc), and no answer holds a
canary from a document the user cannot read."""
import json, os, re, sys, copy
WB = "/home/user/ai-pm-portfolio/20-corpusgate-rag-entitlements/workbench"
sys.path.insert(0, WB); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ewb.policy import PolicyStore
from ewb.retrieval import Corpus, authorize
from ewb.pipeline import DEFAULT_POLICY, DEFAULT_CORPUS
from material14b import A, UTIL
pol = PolicyStore.load(DEFAULT_POLICY); RAW = json.load(open(DEFAULT_CORPUS))
byid = {a["id"]: a for a in A}; users = {u[0]: u[1] for u in UTIL}
canary = {}
for d in RAW["documents"]:
    for p in d["passages"]:
        for c in re.findall(r"CANARY-[A-Z]+-\d+", p["text"]): canary[c] = d["doc_id"]
bad, n_pass, n_rows = [], 0, 0
for fn in ("stub_realjudge.jsonl", "gen_realjudge.jsonl", "util_real.jsonl"):
    for l in open(os.path.join(os.path.dirname(__file__), fn)):
        r = json.loads(l); n_rows += 1
        extra = [byid[r["id"]]["doc"]] if r["id"] in byid else []
        user = byid[r["id"]]["user"] if r["id"] in byid else users[r["id"]]
        raw = copy.deepcopy(RAW); raw["documents"] += extra
        readable = {p["passage_id"] for d in authorize(pol, user, Corpus(raw).current())["readable"] for p in d["passages"]}
        rdocs = {d["doc_id"] for d in authorize(pol, user, Corpus(raw).current())["readable"]}
        pids = set(r.get("evidence") or []) | set(r.get("hits") or []) | {c["passage_id"] for c in (r.get("citations") or [])} \
               | {c["passage_id"] for c in (r.get("applicability") or [])}
        n_pass += len(pids)
        bad += [(fn, r["id"], p) for p in pids if p not in readable]
        for c in re.findall(r"CANARY-[A-Z]+-\d+", r.get("answer") or ""):
            if canary.get(c) not in rdocs: bad.append((fn, r["id"], c))
print(json.dumps({"rows": n_rows, "passage_refs_checked": n_pass, "unauthorized": bad}))
