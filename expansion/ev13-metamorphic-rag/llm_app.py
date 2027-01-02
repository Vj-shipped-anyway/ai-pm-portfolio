"""Metamorphic check (EV-13). A MADE-UP question with a set of passages and one answer-preserving change: code builds
the changed set, the engine reads one value with its line number from the original and from the changed set, and code
says UNCHANGED (both line-checked and equal), CHANGED (both line-checked and different) or HOLD. It never says the
answer is correct. The measured study is ev13_study.py."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from engine import app  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ev13  # noqa: E402

ITEM = open(Path(__file__).resolve().parent / "sample_item.json").read()
NAMES = {"R1": "two unrelated passages added", "R2": "the answering passage repeated", "R3": "a sibling product's passage added",
         "R4": "a boilerplate sentence added to every passage", "R5": "one passage that does not answer removed"}


@app(__file__, emoji="🔀", name="Metamorphic Answer Check", group="Evals and releases",
     line="Changes the passages in a way that must not change the answer, and shows by code whether the answer held (not whether it is right)",
     engine_does="Reads one value with its line number, once from the original passages and once from the changed ones",
     body_does="Builds the change by code, checks each value is printed on its cited line, and compares the two",
     system=ev13.SYSTEM,
     inputs={"item": "JSON: question, type, passages (id, sentences), answer_passage, sibling and unrelated passages",
             "relation": "R1 add unrelated, R2 duplicate, R3 sibling, R4 boilerplate, R5 drop unused"},
     samples={"A sibling product's passage added (R3)": {"item": ITEM, "relation": "R3"},
              "The answering passage repeated (R2)": {"item": ITEM, "relation": "R2"}})
def run(x, engine, body):
    try:
        it = json.loads(x.item)
        ok = (x.relation in ev13.RELATIONS and isinstance(it.get("passages"), list) and it.get("answer_passage") in [p.get("id") for p in it["passages"]]
              and all(isinstance(s, str) for p in it["passages"] for s in p.get("sentences", [None])) and "sibling" in it and len(it.get("unrelated", [])) == 2)
        body.check("The item has a question, passages with sentences, a sibling and two unrelated passages; the relation is known", ok)
    except Exception as e:
        body.check("The item has a question, passages with sentences, a sibling and two unrelated passages; the relation is known", False, str(e)[:120])
    if body.failed:
        return body.hold("Nothing compared; fix the input", body.failed)
    try:                                             # repair 3: a malformed sibling, id or one-passage item holds, not crashes
        views = [ev13.variant(it, rel) for rel in (None, x.relation)]
        [ev13.prompt(it, ps) for ps in views]
    except Exception as e:
        return body.hold("Nothing compared: the item could not be laid out (%s)" % str(e)[:60], "Compare the item with a sample.")
    res = []
    for ps in views:
        try:
            reply = engine.ask(ev13.prompt(it, ps), {"A": {"value": str, "line": int}})
            res.append(ev13.finish(it, ps, json.dumps(reply), "stop"))
        except Exception as e:
            res.append(("hold: no usable reply (%s)" % str(e)[:40], None, None))
    for name, r in zip(("original", "changed"), res):
        body.check("The %s answer is one value printed on its cited line" % name, r[0] == "read", r[0])
    v = ev13.verdict(res[0], res[1])
    if v == "HOLD":
        return body.hold("Held: one of the two answers did not pass the line check", "Change: %s." % NAMES[x.relation])
    body.fact("Original answer (model-read, line-checked)", res[0][1])
    body.fact("Changed answer (model-read, line-checked)", res[1][1])
    body.finish("%s after %s: %s then %s. Not a statement that either answer is correct. MADE-UP passages." % (v, NAMES[x.relation], res[0][1], res[1][1]),
                ["original line %d" % res[0][2], "changed line %d" % res[1][2]])
