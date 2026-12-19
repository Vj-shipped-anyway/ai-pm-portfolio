import json, sys, re, random, itertools
WB = "/home/user/ai-pm-portfolio/20-corpusgate-rag-entitlements/workbench"
sys.path.insert(0, WB)
from ewb import scope as sc
from ewb.scope import ScopeIndex, GENERIC, _words, _acronyms, _one_edit, _stem, _norm
S = ScopeIndex.load()
docs = json.load(open(WB + "/data/corpus.json"))["documents"]
GOV = {"policy", "procedure", "standard", "minutes", "plan"}
TEXT = {p["passage_id"]: (p["text"], d["title"]) for d in docs if d.get("status") == "current" and d.get("doc_type") in GOV for p in d["passages"]}
rows = json.load(open("/home/user/checker_scope2/results.json"))
# end-to-end upper bound: OUT/TRICK-R refused only if NO governing passage applies
R = [r for r in rows if r["expected"] == "R"]
e2e_miss = [r for r in R if r["got"] == "A" or r["other_applies"]]
print("expected-R refused by every passage: %d/%d" % (len(R) - len(e2e_miss), len(R)))
O = [r for r in rows if r["expected"] == "R" and r["cat"] == "OUT"]
print("OUT only, refused by every passage: %d/%d" % (sum(1 for r in O if not (r["got"] == "A" or r["other_applies"])), len(O)))
# 1. scope-bearing words in GENERIC: generic words that are vocabulary terms or passage in_scope_terms / passage words
voc_words = {w for dim in S.vocabulary.values() for ts in dim.values() for t in ts for w in _words(t)}
pas_words = {w for pid, (t, ti) in TEXT.items() for w in _words(t)}
print("\nGENERIC ∩ vocabulary-term words:", sorted(GENERIC & voc_words))
print("GENERIC ∩ passage-text words:", sorted(GENERIC & pas_words))
neg_words = {"rather", "instead", "excluding", "except", "other"}
print("negator words not in GENERIC:", sorted(neg_words - GENERIC))
# 2. acronyms of passage text+title that are real-looking words or vocab words
for pid, (t, ti) in TEXT.items():
    acr = {a for a in _acronyms(_words(t + " " + ti)) if len(a) >= 3}
    hits = sorted(a for a in acr if a in voc_words or a in {"sar", "ctr", "car", "atm", "pto", "kyc", "cre", "vpn", "uat", "sba", "pin", "fee", "art", "tax", "bar", "cat", "eat", "net", "pay", "ach", "nsf", "euc", "llm", "pos", "cnp", "otp", "mfa"})
    if hits: print("acronym collisions", pid, hits)
# 3. typo rule: vocabulary words (any dimension) not known to passage but accepted as one-letter typo of a known word
for pid, (t, ti) in TEXT.items():
    e = S.passages[pid]
    kw = _words(t + " " + ti) + [w for x in e.get("in_scope_terms", []) for w in _words(x)]
    known = {_stem(w) for w in kw} | set(kw)
    acc = []
    for w in sorted(voc_words | {"employer", "employers", "minor", "loans", "learn", "spent", "waged", "renew", "pages", "failed", "sale"}):
        if w in GENERIC or _stem(w) in known or len(w) < 5: continue
        k = [k for k in known if len(k) >= 4 and (_one_edit(w, k) or _one_edit(_stem(w), k))]
        if k: acc.append((w, k[0]))
    if acc: print("typo-accepted", pid, acc)
# 4. negation alignment fuzz
random.seed(1)
toks = ["not", "a", "card-not-present", "full-time", "x'y", "isn't", "3,000", "e-commerce", "foo_bar", "and/or", "café", "it’s", "'90s", "--", "-x", "non-production", "sev-1", "tier"]
bad = 0
for _ in range(20000):
    q = " ".join(random.choice(toks) for _ in range(random.randint(2, 8)))
    qw = _words(q)
    raw = re.findall(r"[a-z0-9'’]+(?:-[a-z0-9'’]+)*", q.lower())
    m = []
    for r in raw: m.extend(["#"] * len(_words(r)) if "-" in r else _words(r))
    if len(m) != len(qw): bad += 1; ex = (q, qw, m)
print("\nnegation alignment mismatches in fuzz:", bad, ex if bad else "")
