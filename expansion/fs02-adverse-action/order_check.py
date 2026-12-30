"""Exploratory: does a temperature-0 output depend on the prompt run just before it?
Usage: python order_check.py PROJECT_DIR MODELS_DIR. For each id whose fresh rerun differed, run (a) the id alone in a fresh model and (b) its main-run predecessor then the id."""
import json, sys, os, importlib
proj = sys.argv[1]; sys.path.insert(0, proj); os.chdir(proj)
run = importlib.import_module("run")
from llama_cpp import Llama
F = run.FROZEN; s = F["settings"]
key = "letter" if "fs02" in proj else "output"
main = {json.loads(l)["id"]: json.loads(l) for l in open("logs/" + ("free_q4_k_m.jsonl" if "fs02" in proj else "q4_k_m.jsonl"))}
re_ = {json.loads(l)["id"]: json.loads(l) for l in open("rerun_logs/" + ("free_q4_k_m.jsonl" if "fs02" in proj else "q4_k_m.jsonl"))}
diff = [i for i in re_ if re_[i][key] != main[i][key]]
order = list(main)
if "fs02" in proj:
    items = {a["id"]: a for a in run.DATA}
    msgs = lambda i: [{"role": "system", "content": run.SYSTEM}, {"role": "user", "content": run.user_msg(items[i])}]
else:
    items = {c["id"]: c for c in run.CASES}
    msgs = lambda i: run.messages(items[i])
path = os.path.join(sys.argv[2], F["models"]["q4_k_m"]["file"])   # argv[2] = models folder
def gen(llm, i):
    r = llm.create_chat_completion(messages=msgs(i), temperature=s["temperature"], seed=s["seed"], max_tokens=s["max_tokens"])
    return r["choices"][0]["message"]["content"]
out = []
for i in diff:
    prev = order[order.index(i) - 1] if order.index(i) else None
    llm = Llama(model_path=path, n_ctx=s["n_ctx"], n_threads=s["threads"], seed=s["seed"], verbose=False)
    alone = gen(llm, i)
    llm = Llama(model_path=path, n_ctx=s["n_ctx"], n_threads=s["threads"], seed=s["seed"], verbose=False)
    if prev: gen(llm, prev)
    after_prev = gen(llm, i)
    out.append(f"{i}: alone == main {alone == main[i][key]}, alone == rerun {alone == re_[i][key]}; after main-run predecessor {prev}: == main {after_prev == main[i][key]}")
print("\n".join(out))
