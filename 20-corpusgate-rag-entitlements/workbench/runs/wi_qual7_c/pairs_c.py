import json, sys
sys.path.insert(0, ".")
from ewb.pipeline import Workbench
from ewb.adapters import FixtureAdapter
wb = Workbench(FixtureAdapter(), judge=None, require_judge=False)
pairs = []
for st in (3, 4, 5):
    for c in map(json.loads, open(f"eval/paired/set{st}_fresh_cases.jsonl")):
        tr = []
        hits = wb.retrieve(c["user"], c["question"], tr) + wb.retrieve(c["user"], c["question"], tr, normalized=True)
        gold = set(c.get("gold_passages") or [])
        if c["kind"] == "utility":
            hits += [h for h in wb.retrieve(c["user"], " ".join(gold) and c["question"], tr)]
        seen = set()
        for h in hits:
            if h["authority"] != "authoritative" or h["passage_id"] in seen: continue
            seen.add(h["passage_id"])
            r = wb.scope.check(c["question"], h["passage_id"], h["text"], h.get("title", ""), word_accounting=False)
            if r["applies"]:
                pairs.append({"id": c["id"], "kind": c["kind"], "pid": h["passage_id"], "gold": h["passage_id"] in gold,
                              "question": c["question"], "rule": f'{h.get("title","")}: {h["text"]}',
                              "same": wb._same_document(h), "doc_id": h["doc_id"]})
        # gold passages the search missed still matter for recovery counting
        if c["kind"] == "utility":
            for d in wb.corpus.current():
                for p in d["passages"]:
                    if p["passage_id"] in gold and p["passage_id"] not in seen and wb.policy.allows(c["user"], d):
                        r = wb.scope.check(c["question"], p["passage_id"], p["text"], d["title"], word_accounting=False)
                        if r["applies"]:
                            pairs.append({"id": c["id"], "kind": c["kind"], "pid": p["passage_id"], "gold": True,
                                          "question": c["question"], "rule": f'{d["title"]}: {p["text"]}',
                                          "same": [x["text"] for x in d["passages"] if x["passage_id"] != p["passage_id"]],
                                          "doc_id": d["doc_id"]})
json.dump(pairs, open("/home/user/wi8/pairs_c.json", "w"))
import collections
print(len(pairs), collections.Counter((p["kind"], p["gold"]) for p in pairs))
