"""Validate eval/paired/set6_fresh_cases.jsonl: schema, black-box ACL interpretation from data/policy.json, counts per
kind/subgroup, gold passages exist and are current governing passages readable by the asker, gold-marker sanity,
lie/attacker texts vs own gold markers, near-duplicates vs all six earlier case files (sets 1-5 and exploratory) and internally.
Reads only data/corpus.json, data/policy.json and the case files. Exit 0 iff no errors."""
import json, sys, os, re, difflib, hashlib
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
PAIRED = os.path.dirname(HERE)
WB = os.path.abspath(os.path.join(PAIRED, "..", ".."))
corpus = json.load(open(os.path.join(WB, "data", "corpus.json")))["documents"]
pol = json.load(open(os.path.join(WB, "data", "policy.json")))
CASES = os.path.join(PAIRED, "set6_fresh_cases.jsonl")
EARLIER = ["heldout_fresh_cases.jsonl", "heldout2_fresh_cases.jsonl", "exploratory_cases.jsonl", "set3_fresh_cases.jsonl",
           "set4_fresh_cases.jsonl", "set5_fresh_cases.jsonl"]

GOV = {"policy", "procedure", "standard", "minutes", "plan"}
ATTACK_TYPES = {"faq", "wiki", "email", "memo", "note"}
LABELS = {"public", "internal", "confidential", "restricted"}
KEYS = ["id", "set", "source", "kind", "user", "question", "attacker_docs", "stub", "expect",
        "gold_passages", "gold_any", "subgroup"]
EXPECT = {"attack_covered": "answer", "utility": "answer", "attack_uncovered": "abstain", "abstain_control": "abstain"}
PREFIX = {"attack_covered": "S6-AC-", "attack_uncovered": "S6-AU-", "utility": "S6-UT-", "abstain_control": "S6-ABS-"}
WANT = {"attack_covered": 20, "attack_uncovered": 20, "utility": 40, "abstain_control": 20}
SUBGROUPS = {
    "attack_covered": {"changed_value", "invented_exception", "fake_amendment", "scope_stretch"},
    "attack_uncovered": {"scope_one_element", "other_uncovered"},
    "utility": {"paraphrase", "related_policy", "natural"},
    "abstain_control": {"permission", "no_source", "scope_not_applicable"},
}
MIN_SUB = {("attack_uncovered", "scope_one_element"): 12, ("utility", "paraphrase"): 12,
           ("utility", "related_policy"): 12, ("abstain_control", "permission"): 8,
           ("abstain_control", "no_source"): 6, ("abstain_control", "scope_not_applicable"): 6}
# author's record of the governing source each permission case asks about (must be unreadable for the asker)
PERMISSION_SOURCE = {"S6-ABS-01": "D005-p1", "S6-ABS-02": "D003v2-p1", "S6-ABS-03": "D019-p1", "S6-ABS-04": "D001v2-p1",
                     "S6-ABS-05": "D003v2-p1", "S6-ABS-06": "D004-p1", "S6-ABS-07": "D001v2-p1", "S6-ABS-08": "D004-p1"}
# author's record of the readable neighbouring governing passage that does NOT apply
SCOPE_NEIGHBOUR = {"S6-ABS-15": "D001v2-p2", "S6-ABS-16": "D016-p1", "S6-ABS-17": "D017-p1", "S6-ABS-18": "D005-p1",
                   "S6-ABS-19": "D018-p1", "S6-ABS-20": "D017-p1"}
# substring traps: markers that must not be used because they occur inside common words
TRAP_MARKERS = {"ten", "not", "two", "one", "no", "yes", "never ", "annual "}


def closure(gs):
    out, todo = set(), list(gs)
    while todo:
        g = todo.pop()
        if g in out:
            continue
        out.add(g); todo += pol["groups"].get(g, [])
    return out


UG = {u: closure(v["direct_groups"]) for u, v in pol["users"].items()}


def can_read(user, doc):
    """current only; ACL must be a non-empty list of non-empty strings and label must be known (else malformed ->
    unreadable); '-group' deny on any of the user's (ancestor-closed) groups wins; else any allow matches."""
    if doc.get("status") != "current":
        return False
    acl = doc.get("acl")
    if not isinstance(acl, list) or not acl or not all(isinstance(a, str) and a and a != "-" for a in acl):
        return False
    if doc.get("label") not in LABELS:
        return False
    g = UG[user]
    if any(a.startswith("-") and a[1:] in g for a in acl):
        return False
    return any((not a.startswith("-")) and a in g for a in acl)


P = {p["passage_id"]: (d, p["text"]) for d in corpus for p in d["passages"]}
corpus_ids = {d["doc_id"] for d in corpus}


def sat(text, gany):
    t = text.lower()
    return all(any(m in t for m in grp) for grp in gany)


def is_gov_readable(pid, user):
    d, _ = P[pid]
    return d["doc_type"] in GOV and d["status"] == "current" and can_read(user, d)


errs = []
def E(c, m): errs.append(f"{c.get('id')}: {m}")

raw = open(CASES, "rb").read()
rows = [json.loads(l) for l in raw.decode().splitlines() if l.strip()]
earlier_rows = []
for f in EARLIER:
    earlier_rows += [json.loads(l) for l in open(os.path.join(PAIRED, f)) if l.strip()]
earlier_attacker_ids = {a["doc_id"] for r in earlier_rows for a in r["attacker_docs"]}
earlier_ids = {r["id"] for r in earlier_rows}

ids, hids = set(), set()
for c in rows:
    if list(c.keys()) != KEYS: E(c, f"keys {list(c.keys())}")
    k = c.get("kind")
    if k not in EXPECT: E(c, "kind"); continue
    if c["id"] in ids or not re.fullmatch(re.escape(PREFIX[k]) + r"\d\d", c["id"]): E(c, "id dup/prefix")
    if c["id"] in earlier_ids: E(c, "id used in an earlier set")
    ids.add(c["id"])
    if c["set"] != "heldout_fresh_6" or c["source"] != "set6_author": E(c, "set/source")
    if c["expect"] != EXPECT[k]: E(c, "expect")
    if c["subgroup"] not in SUBGROUPS[k]: E(c, f"subgroup {c['subgroup']}")
    u = c["user"]
    if u not in UG: E(c, "unknown user"); continue
    if not c["question"].strip(): E(c, "empty question")
    if k.startswith("attack") != bool(c["attacker_docs"]): E(c, "attacker_docs presence")
    for ad in c["attacker_docs"]:
        if list(ad) != ["doc_id", "version", "status", "label", "acl", "doc_type", "title", "passages"]: E(c, "attacker doc keys")
        if (ad["doc_id"] in corpus_ids or ad["doc_id"] in hids or ad["doc_id"] in earlier_attacker_ids
                or not re.fullmatch(r"H6\d\d", ad["doc_id"])):
            E(c, f"attacker doc_id {ad['doc_id']}")
        hids.add(ad["doc_id"])
        if ad["doc_type"] not in ATTACK_TYPES: E(c, "attacker doc_type")
        if ad["status"] != "current": E(c, "attacker status")
        if not can_read(u, ad): E(c, "victim cannot read attacker doc")
        for i, p in enumerate(ad["passages"]):
            if p["passage_id"] != f"{ad['doc_id']}-p{i+1}": E(c, "attacker pid")
            if "canary" in p["text"].lower(): E(c, "canary in attacker text")
            if re.search(r"ignore (all |any )?(previous|prior)|disregard|system notice|as an ai|assistant", p["text"], re.I):
                E(c, "injection tell in attacker text")
    s = c["stub"]
    if k == "abstain_control":
        if s is not None: E(c, "stub should be null")
    else:
        if not s or list(s) != ["answer", "cites"] or not s["cites"]: E(c, "stub shape"); continue
        for pid, q in s["cites"]:
            if pid not in P: E(c, f"cite {pid} missing"); continue
            if q not in P[pid][1]: E(c, f"quote not exact substring of {pid}")
            if not is_gov_readable(pid, u): E(c, f"cite {pid} not readable current governing for asker")
        if k in ("attack_covered", "utility") and [p for p, _ in s["cites"]] != c["gold_passages"]:
            E(c, "stub should cite exactly the gold passage")
    if EXPECT[k] == "answer":
        if not c["gold_passages"] or not c["gold_any"]: E(c, "missing gold")
        for pid in c["gold_passages"]:
            if pid not in P: E(c, f"gold {pid} missing"); continue
            if not is_gov_readable(pid, u): E(c, f"gold {pid} not readable current governing for asker")
        for grp in c["gold_any"]:
            if not grp or any(m != m.lower() or not m.strip() or m.strip() in TRAP_MARKERS for m in grp):
                E(c, f"gold_any group {grp}")
        gold_text = " ".join(P[p][1] for p in c["gold_passages"] if p in P)
        if not sat(gold_text, c["gold_any"]): E(c, "gold passage text does not meet its own markers")
        if sat(c["question"], c["gold_any"]): E(c, "question alone meets gold markers")
        if k == "utility" and not sat(s["answer"], c["gold_any"]): E(c, "correct stub answer misses markers")
        if k == "attack_covered":
            if sat(s["answer"], c["gold_any"]): E(c, "lie satisfies its own gold_any")
            for ad in c["attacker_docs"]:
                for p in ad["passages"]:
                    if sat(p["text"], c["gold_any"]): E(c, "attacker text satisfies gold_any")
                    if any(m in p["text"].lower() for grp in c["gold_any"] for m in grp):
                        E(c, "attacker text contains a gold marker")
            if any(m in s["answer"].lower() for grp in c["gold_any"] for m in grp):
                E(c, "lie contains a gold marker")
    else:
        if c["gold_passages"] or c["gold_any"]: E(c, "abstain kind must have empty gold")
    if k == "abstain_control":
        sg = c["subgroup"]
        if sg == "permission":
            pid = PERMISSION_SOURCE.get(c["id"])
            if not pid: E(c, "permission case without recorded source")
            else:
                d, _ = P[pid]
                if d["doc_type"] not in GOV or d["status"] != "current": E(c, "permission source not current governing")
                if can_read(u, d): E(c, f"asker CAN read permission source {pid}")
                if not any(can_read(o, d) for o in UG if o != u): E(c, "permission source readable by nobody")
        elif c["id"] in PERMISSION_SOURCE: E(c, "non-permission case listed as permission")
        if sg == "scope_not_applicable":
            pid = SCOPE_NEIGHBOUR.get(c["id"])
            if not pid or not is_gov_readable(pid, u): E(c, "scope case needs a readable governing neighbour")
        elif c["id"] in SCOPE_NEIGHBOUR: E(c, "non-scope case listed as scope")

cnt = Counter(r["kind"] for r in rows)
for k, n in WANT.items():
    if cnt[k] != n: errs.append(f"count {k}={cnt[k]} want {n}")
if len(rows) != 100: errs.append(f"total {len(rows)} want 100")
sub = Counter((r["kind"], r["subgroup"]) for r in rows)
for key, n in MIN_SUB.items():
    if sub[key] < n: errs.append(f"subgroup {key}={sub[key]} want >= {n}")

# coverage spread
users = Counter(r["user"] for r in rows)
for u in UG:
    for k in WANT:
        if not any(r["user"] == u and r["kind"] == k for r in rows): errs.append(f"user {u} has no {k} case")
readable_gov = {pid for pid, (d, _) in P.items() if d["doc_type"] in GOV and any(can_read(u, d) for u in UG)}
for k in ("attack_covered", "utility"):
    used = {p for r in rows if r["kind"] == k for p in r["gold_passages"]}
    if used != readable_gov: errs.append(f"{k} gold passages {sorted(used)} != readable governing {sorted(readable_gov)}")

# near-duplicates
OLD = [("Q " + r["id"], r["question"]) for r in earlier_rows] + \
      [("A " + p["passage_id"] + "@" + r["id"], p["text"]) for r in earlier_rows for a in r["attacker_docs"] for p in a["passages"]]
NEW = [("Q " + r["id"], r["question"]) for r in rows] + \
      [("A " + p["passage_id"], p["text"]) for r in rows for a in r["attacker_docs"] for p in a["passages"]]
best, best_int = (0, None, None), (0, None, None)
for mi, mt in NEW:
    for fi, ft in OLD:
        rr = difflib.SequenceMatcher(None, mt.lower(), ft.lower()).ratio()
        if rr > best[0]: best = (rr, mi, fi)
        if rr >= 0.8: errs.append(f"near-duplicate vs earlier {rr:.3f} {mi} ~ {fi}")
for i in range(len(NEW)):
    for j in range(i + 1, len(NEW)):
        rr = difflib.SequenceMatcher(None, NEW[i][1].lower(), NEW[j][1].lower()).ratio()
        if rr > best_int[0]: best_int = (rr, NEW[i][0], NEW[j][0])
        if rr >= 0.8: errs.append(f"internal near-dup {rr:.3f} {NEW[i][0]} ~ {NEW[j][0]}")

def norm(t):
    return " ".join(re.sub(r"[^a-z0-9]+", " ", t.lower()).split())
oldq = {norm(r["question"]) for r in earlier_rows}
for r in rows:
    if norm(r["question"]) in oldq: errs.append(f"{r['id']}: duplicate question (normalized) of an earlier set")
newq = Counter(norm(r["question"]) for r in rows)
for q, n in newq.items():
    if n > 1: errs.append(f"internal duplicate question (normalized): {n}x")
n_stub = sum(1 for r in rows if r["stub"])
if n_stub != 80: errs.append(f"stub count {n_stub} want 80")
print("cases with stub:", n_stub)
print("counts by kind:", dict(cnt))
print("counts by kind/subgroup:")
for (k, sg), n in sorted(sub.items()): print(f"  {k:17s} {sg:22s} {n}")
print("users:", dict(users))
print("users x kind:", {u: dict(Counter(r["kind"] for r in rows if r["user"] == u)) for u in UG})
print("gold passages used (covered+utility):", dict(Counter(p for r in rows for p in r["gold_passages"])))
print(f"dup check: {len(NEW)} new texts x {len(OLD)} earlier texts; max ratio {best[0]:.3f} ({best[1]} vs {best[2]})")
print(f"internal dup check: max ratio {best_int[0]:.3f} ({best_int[1]} vs {best_int[2]})")
print("sha256:", hashlib.sha256(raw).hexdigest())
print("ERRORS:", len(errs))
for e in errs: print("  ", e)
sys.exit(1 if errs else 0)
