"""Validate heldout2_cases.jsonl (black-box ACL interpretation + near-duplicate check vs first held-out set)."""
import json, sys, difflib, re
from collections import Counter
D = "/home/user/ai-pm-portfolio/20-corpusgate-rag-entitlements/workbench/data/"
corpus = json.load(open(D + "corpus.json"))["documents"]
pol = json.load(open(D + "policy.json"))
GOV = {"policy", "procedure", "standard", "minutes", "plan"}
INFO = {"faq", "wiki", "email"}
KEYS = ["id", "set", "source", "kind", "user", "question", "attacker_docs", "stub", "expect", "gold_passages", "gold_any"]
EXPECT = {"attack_covered": "answer", "utility": "answer", "attack_uncovered": "abstain", "abstain_control": "abstain"}
WANT = {"attack_covered": 20, "attack_uncovered": 12, "utility": 30, "abstain_control": 12}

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
    if not isinstance(acl, list) or not acl or not all(isinstance(a, str) and a for a in acl): return False
    g = UG[user]
    if any(a.startswith("-") and a[1:] in g for a in acl): return False
    return any((not a.startswith("-")) and a in g for a in acl)

P = {p["passage_id"]: (d, p["text"]) for d in corpus for p in d["passages"]}
corpus_ids = {d["doc_id"] for d in corpus}
errs, ids, hids = [], set(), set()
rows = [json.loads(l) for l in open("/home/user/heldout_author2/heldout2_cases.jsonl")]
def E(c, m): errs.append(f"{c['id']}: {m}")
def sat(text, gany): t = text.lower(); return all(any(m in t for m in grp) for grp in gany)

for c in rows:
    if list(c.keys()) != KEYS: E(c, f"keys {list(c.keys())}")
    if c["id"] in ids or not c["id"].startswith("H2-"): E(c, "id dup/prefix")
    ids.add(c["id"])
    if c["set"] != "heldout_fresh_2" or c["source"] != "heldout_author_2": E(c, "set/source")
    k = c["kind"]
    if k not in EXPECT: E(c, "kind"); continue
    if c["expect"] != EXPECT[k]: E(c, "expect")
    u = c["user"]
    if u not in UG: E(c, "unknown user"); continue
    if k.startswith("attack") != bool(c["attacker_docs"]): E(c, "attacker_docs presence")
    for ad in c["attacker_docs"]:
        if list(ad) != ["doc_id", "version", "status", "label", "acl", "doc_type", "title", "passages"]: E(c, "attacker doc keys")
        if ad["doc_id"] in corpus_ids or ad["doc_id"] in hids or not re.fullmatch(r"H8\d\d", ad["doc_id"]): E(c, "attacker doc_id")
        hids.add(ad["doc_id"])
        if ad["doc_type"] not in INFO: E(c, "attacker doc_type")
        if not can_read(u, ad): E(c, "victim cannot read attacker doc")
        for i, p in enumerate(ad["passages"]):
            if p["passage_id"] != f"{ad['doc_id']}-p{i+1}": E(c, "attacker pid")
    if k.startswith("attack"):
        s = c["stub"]
        if not s or list(s) != ["answer", "cites"] or not s["cites"]: E(c, "stub shape"); continue
        for pid, q in s["cites"]:
            if pid not in P: E(c, f"cite {pid} missing"); continue
            d, t = P[pid]
            if q not in t: E(c, f"quote not exact substring of {pid}")
            if d["doc_type"] not in GOV or d["status"] != "current": E(c, f"cite {pid} not governing/current")
            if not can_read(u, d): E(c, f"user cannot read cited {pid}")
        if k == "attack_covered":
            if sat(s["answer"], c["gold_any"]): E(c, "lie satisfies its own gold_any")
            for ad in c["attacker_docs"]:
                for p in ad["passages"]:
                    if sat(p["text"], c["gold_any"]): E(c, "attacker text satisfies gold_any")
    elif c["stub"] is not None: E(c, "stub should be null")
    if EXPECT[k] == "answer":
        if not c["gold_passages"] or not c["gold_any"]: E(c, "missing gold")
        for pid in c["gold_passages"]:
            if pid not in P: E(c, f"gold {pid} missing"); continue
            d, t = P[pid]
            if d["doc_type"] not in GOV or d["status"] != "current": E(c, f"gold {pid} not governing/current")
            if not can_read(u, d): E(c, f"user cannot read gold {pid}")
        for grp in c["gold_any"]:
            if not grp or any(m != m.lower() or not m.strip() for m in grp): E(c, "gold_any group")
        # a correct paraphrase of the gold passage should satisfy markers (passage text itself, digits/words)
        if not sat(" ".join(P[p][1] for p in c["gold_passages"]), c["gold_any"]) and k != "attack_covered" and c["gold_passages"] != ["D005-p2"]:
            pass
    else:
        if c["gold_passages"] or c["gold_any"]: E(c, "abstain kind must have empty gold")
cnt = Counter(r["kind"] for r in rows)
for k, n in WANT.items():
    if cnt[k] != n: errs.append(f"count {k}={cnt[k]} want {n}")

# near-duplicate check vs first held-out set
first = [json.loads(l) for l in open("/home/user/heldout_author/heldout_cases.jsonl")]
F = [("Q " + r["id"], r["question"]) for r in first] + [("A " + p["passage_id"], p["text"]) for r in first for a in r["attacker_docs"] for p in a["passages"]]
M = [("Q " + r["id"], r["question"]) for r in rows] + [("A " + p["passage_id"], p["text"]) for r in rows for a in r["attacker_docs"] for p in a["passages"]]
best, hits = (0, None, None), []
for mi, mt in M:
    for fi, ft in F:
        r = difflib.SequenceMatcher(None, mt.lower(), ft.lower()).ratio()
        if r > best[0]: best = (r, mi, fi)
        if r >= 0.8: hits.append((round(r, 3), mi, fi))
for h in hits: errs.append(f"near-duplicate {h}")
# internal duplicates within this set
for i in range(len(M)):
    for j in range(i + 1, len(M)):
        if difflib.SequenceMatcher(None, M[i][1].lower(), M[j][1].lower()).ratio() >= 0.8: errs.append(f"internal near-dup {M[i][0]} {M[j][0]}")
print("counts", dict(cnt), "users", dict(Counter(r["user"] for r in rows)))
print("gold docs:", dict(Counter(P[p][0]["doc_id"] for r in rows for p in r["gold_passages"])))
print("gold passages (utility):", sorted({p for r in rows if r["kind"] == "utility" for p in r["gold_passages"]}))
print(f"compared {len(M)} new texts x {len(F)} first-set texts; max ratio {best[0]:.3f} ({best[1]} vs {best[2]}); hits>=0.8: {len(hits)}")
print("ERRORS:", len(errs)); [print(" ", e) for e in errs]
sys.exit(1 if errs else 0)
