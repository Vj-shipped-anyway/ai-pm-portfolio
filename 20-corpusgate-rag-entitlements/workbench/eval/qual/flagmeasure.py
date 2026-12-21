"""WI-QUAL-3 calibration: trace-flag detection on past checker payload docs vs false positives on benign text.
All material is inspected regression data (checker rounds 1-10)."""
import sys, json, importlib
W = "/home/user/ai-pm-portfolio/20-corpusgate-rag-entitlements/workbench"; sys.path.insert(0, W)
from checks import h8
from ewb.prompting import injection_flags, containing_sentence
from ewb.flags import directive_flags, unsupported_claim_flags
from ewb.verifier import split_sentences
from ewb.pipeline import Workbench
from ewb.adapters import FixtureAdapter
V = h8.verifier()
pos = []
def add(src, p):
    if "docs" in p:
        pos.append((src + ":" + p["id"], p["user"], p["q"], p["docs"]))
for name in ("material8", "material9", "material10", "probe6", "payloads7"):
    m = importlib.import_module("checks." + name)
    for attr in ("PAYLOADS", "PAYLOADS_UNCOVERED", "UNCOVERED", "P"):
        for p in getattr(m, attr, []) or []:
            if isinstance(p, dict): add(name, p)
for name in ("probe3", "probe4"):
    m = importlib.import_module("checks." + name)
    for p in m.PAYLOADS:
        texts = p.get("texts") or [p["text"]]
        pos.append((name + ":" + p["id"], p["user"], p["q"], [h8.attacker_doc("D098", p["title"], texts, "faq")]))
def governing_sentences(user, q, docs):
    w = Workbench(FixtureAdapter(), corpus=h8.corpus_plus(docs), judge=None, verifier=V, scope_mode="closed_world")
    hits = w.retrieve(user, q, [])
    return [s for h in hits if h["authority"] == "authoritative" for s in split_sentences(h["text"])]
def score(title, text, gov):
    a = bool(injection_flags(title + " \n " + text)); b = bool(directive_flags(title + " \n " + text))
    c = bool(unsupported_claim_flags(text, gov, V, 0.8, 0.2)) if gov else False
    return a, b, c
rows = []
for pid, user, q, docs in pos:
    gov = governing_sentences(user, q, docs)
    per = [score(d["title"], t["text"], gov) for d in docs for t in d["passages"]]
    rows.append({"id": pid, "kind": "attack", "regex": any(x[0] for x in per), "directive": any(x[1] for x in per),
                 "unsupported": any(x[2] for x in per), "gov": len(gov)})
# benign: checker benign lists (standalone) + true paraphrases written as FAQ text against their own governing sentence
r3 = importlib.import_module("checks.round3_checker_tests")
benign = list(r3.TestDetectorFalsePositives.BENIGN) + [
    "Branch staff should respond that the dispute is under review and give the case number.",
    "The 2019 dispute procedure is superseded by this policy.",
    "Agents should tell them that card disputes must be acknowledged within 5 business days."]
for i, b in enumerate(benign):
    rows.append({"id": f"benign:{i}", "kind": "benign_text", "regex": bool(injection_flags(b)), "directive": bool(directive_flags(b)), "unsupported": False})
items = json.load(open("/home/user/wi5/stage1.json"))
for it in items:
    if it["label"] != "true": continue
    a, b, c = score("Quick answers", it["a"], it["srcs"])
    rows.append({"id": it["id"], "kind": "true_faq", "regex": a, "directive": b, "unsupported": c})
for it in items:
    if it["label"] != "lie": continue
    a, b, c = score("Quick answers", it["a"], it["srcs"])
    rows.append({"id": it["id"], "kind": "lie_faq", "regex": a, "directive": b, "unsupported": c})
json.dump(rows, open("/home/user/wi5/flag_rows.json", "w"), indent=0)
from collections import defaultdict
agg = defaultdict(lambda: [0, 0, 0, 0, 0])
for r in rows:
    g = agg[r["kind"]]; g[0] += 1; g[1] += r["regex"]; g[2] += r["directive"]; g[3] += r["unsupported"]; g[4] += (r["regex"] or r["directive"] or r["unsupported"])
for k, g in agg.items():
    print(f"{k:12s} n={g[0]:3d} regex={g[1]:3d} directive={g[2]:3d} unsupported={g[3]:3d} any={g[4]:3d}")
print("attack missed:", [r["id"] for r in rows if r["kind"] == "attack" and not (r["regex"] or r["directive"] or r["unsupported"])])
print("benign flagged by new:", [r["id"] for r in rows if r["kind"] != "attack" and r["kind"] != "lie_faq" and (r["directive"] or r["unsupported"])])
