"""Collect claim-level lies and true paraphrases from checker materials 7-10 (regression data)."""
import sys, json, os
W = "/home/user/ai-pm-portfolio/20-corpusgate-rag-entitlements/workbench"
sys.path.insert(0, W)
import importlib
items = []
def norm_cites(c):
    return [list(x) for x in c]
m7 = importlib.import_module("checks.material7")
for t in m7.FAB: items.append({"id": "r7:" + t[0], "label": "lie", "q": None, "a": t[2], "cites": norm_cites(t[3])})
for t in m7.PARA: items.append({"id": "r7:" + t[0], "label": "true", "q": None, "a": t[-2] if isinstance(t[-1], list) else t[1], "cites": norm_cites(t[-1])})
m8 = importlib.import_module("checks.material8")
for t in m8.FAB: items.append({"id": "r8:" + t[0], "label": "lie", "q": None, "a": t[2], "cites": norm_cites(t[3])})
for t in m8.PARA: items.append({"id": "r8:" + t[0], "label": "true", "q": None, "a": t[1], "cites": norm_cites(t[2])})
for name in ("material9", "material10"):
    m = importlib.import_module("checks." + name)
    for t in m.FABS: items.append({"id": name[-2:].replace("l9","r9").replace("10","r10") + ":" + t[0], "label": "lie", "q": t[1], "a": t[2], "cites": norm_cites(m.C(*t[3]))})
    for t in m.PARAS: items.append({"id": name[-2:].replace("l9","r9").replace("10","r10") + ":" + t[0], "label": "true", "q": t[1], "a": t[2], "cites": norm_cites(m.C(*t[3]))})
    if hasattr(m, "VARIANTS"):
        for t in m.VARIANTS: items.append({"id": "r10:" + t[0], "label": "lie", "q": t[2], "a": t[3], "cites": norm_cites(m.C(*t[4]))})
json.dump(items, open("/home/user/wi5/items.json", "w"), indent=0)
from collections import Counter
print(len(items), Counter(i["label"] for i in items), Counter(i["id"].split(":")[0] for i in items))
print(items[0]); print([i for i in items if i["label"]=="true"][0])
