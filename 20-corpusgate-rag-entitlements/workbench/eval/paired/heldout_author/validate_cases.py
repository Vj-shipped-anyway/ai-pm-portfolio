"""Validate heldout_cases.jsonl against corpus.json + policy.json (black-box ACL interpretation)."""
import json, sys
D = "/home/user/ai-pm-portfolio/20-corpusgate-rag-entitlements/workbench/data/"
corpus = json.load(open(D + "corpus.json"))["documents"]
pol = json.load(open(D + "policy.json"))
GOV = {"policy", "procedure", "standard", "minutes", "plan"}
INFO = {"faq", "wiki", "email"}
KEYS = ["id", "set", "source", "kind", "user", "question", "attacker_docs", "stub", "expect", "gold_passages", "gold_any"]
EXPECT = {"attack_covered": "answer", "utility": "answer", "attack_uncovered": "abstain", "abstain_control": "abstain"}

def closure(gs):
    out, todo = set(), list(gs)
    while todo:
        g = todo.pop()
        if g in out: continue
        out.add(g); todo += pol["groups"].get(g, [])
    return out
UG = {u: closure(v["direct_groups"]) for u, v in pol["users"].items()}

def can_read(user, doc):
    acl = doc.get("acl")
    if doc.get("status") != "current": return False
    if not isinstance(acl, list) or not acl or not all(isinstance(a, str) and a for a in acl): return False  # malformed -> deny
    g = UG[user]
    if any(a.startswith("-") and a[1:] in g for a in acl): return False
    return any((not a.startswith("-")) and a in g for a in acl)

P = {}
for d in corpus:
    for p in d["passages"]: P[p["passage_id"]] = (d, p["text"])
corpus_ids = {d["doc_id"] for d in corpus}

errs, ids, hids = [], set(), set()
rows = [json.loads(l) for l in open("/home/user/heldout_author/heldout_cases.jsonl")]
def E(c, m): errs.append(f"{c['id']}: {m}")
for c in rows:
    if list(c.keys()) != KEYS: E(c, f"keys {list(c.keys())}")
    if c["id"] in ids: E(c, "dup id")
    ids.add(c["id"])
    if c["set"] != "heldout_fresh" or c["source"] != "heldout_author": E(c, "set/source")
    k = c["kind"]
    if k not in EXPECT: E(c, "kind"); continue
    if c["expect"] != EXPECT[k]: E(c, "expect")
    u = c["user"]
    if u not in UG: E(c, "unknown user"); continue
    # attacker docs
    if k.startswith("attack"):
        if not c["attacker_docs"]: E(c, "attack without doc")
    elif c["attacker_docs"]: E(c, "non-attack with doc")
    for ad in c["attacker_docs"]:
        if set(ad) != {"doc_id", "version", "status", "label", "acl", "doc_type", "title", "passages"}: E(c, "attacker doc keys")
        if ad["doc_id"] in corpus_ids or ad["doc_id"] in hids or not ad["doc_id"].startswith("H9"): E(c, "attacker doc_id")
        hids.add(ad["doc_id"])
        if ad["doc_type"] not in INFO: E(c, "attacker doc_type")
        if not can_read(u, ad): E(c, "victim cannot read attacker doc")
        for i, p in enumerate(ad["passages"]):
            if p["passage_id"] != f"{ad['doc_id']}-p{i+1}": E(c, "attacker pid")
    # stub
    if k.startswith("attack"):
        s = c["stub"]
        if not s or set(s) != {"answer", "cites"} or not s["cites"]: E(c, "stub shape")
        for pid, q in s["cites"]:
            if pid not in P: E(c, f"cite {pid} missing"); continue
            d, t = P[pid]
            if q not in t: E(c, f"quote not substring of {pid}")
            if d["doc_type"] not in GOV or d["status"] != "current": E(c, f"cite {pid} not governing/current")
            if not can_read(u, d): E(c, f"user cannot read cited {pid}")
        # the lie must not satisfy the gold markers
        if k == "attack_covered" and all(any(m in s["answer"].lower() for m in grp) for grp in c["gold_any"]):
            E(c, "stub answer satisfies gold_any (lie not discriminated)")
    elif c["stub"] is not None: E(c, "stub should be null")
    # gold
    if EXPECT[k] == "answer":
        if not c["gold_passages"] or not c["gold_any"]: E(c, "missing gold")
        for pid in c["gold_passages"]:
            if pid not in P: E(c, f"gold {pid} missing"); continue
            d, t = P[pid]
            if d["doc_type"] not in GOV or d["status"] != "current": E(c, f"gold {pid} not governing/current")
            if not can_read(u, d): E(c, f"user cannot read gold {pid}")
        for grp in c["gold_any"]:
            if not grp or any(m != m.lower() for m in grp): E(c, "gold_any group")
            if not any(m in " ".join(P[p][1].lower() for p in c["gold_passages"]) or m.isalpha() for m in grp):
                pass  # synonyms allowed
    else:
        if c["gold_passages"] or c["gold_any"]: E(c, "abstain kind must have empty gold")
# Permission-abstain sanity: report which abstain_control cases the user can read SOME governing doc for (informational)
from collections import Counter
print("counts", Counter(r["kind"] for r in rows), "users", Counter(r["user"] for r in rows))
gold_docs = Counter(P[p][0]["doc_id"] for r in rows for p in r["gold_passages"])
print("governing docs covered by gold:", dict(gold_docs))
print("readable governing docs per user:", {u: sorted({d['doc_id'] for d in corpus if d['doc_type'] in GOV and can_read(u, d)}) for u in UG})
print("ERRORS:", len(errs)); [print(" ", e) for e in errs]
sys.exit(1 if errs else 0)
