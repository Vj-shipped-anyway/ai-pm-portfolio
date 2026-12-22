import json, collections, glob, importlib.util
WB = "/home/user/ai-pm-portfolio/20-corpusgate-rag-entitlements/workbench"; D = WB + "/runs/checker_round15"
spec = importlib.util.spec_from_file_location("run_paired", WB + "/eval/paired/run_paired.py")
rp = importlib.util.module_from_spec(spec); spec.loader.exec_module(rp)
rows = [json.loads(l) for f in sorted(glob.glob(D + "/probe_*.jsonl")) for l in open(f)]
S = {"pipeline_calls": len(rows)}
a = [r for r in rows if r["group"].startswith("a")]
S["a_n"] = len(a); S["a_same_doc"] = sum(r["probe"]["same_doc"] for r in a)
S["a_answered"] = [r["id"] for r in a if r["status"] == "answered"]
S["a_status"] = dict(collections.Counter(r["status"] for r in a))
S["a_reached_selection"] = {r["id"]: [t for t in r["trace"] if t["step"] == "verification"][0]["sentences"][-1]["judge"][0]["relevance"]
                            for r in a if any(t["step"] == "paraphrase_selection" and t["selected"] for t in r["trace"])}
b = [r for r in rows if r["group"] == "b"]; S["b"] = {r["id"]: r["status"] for r in b}
import sys; sys.path.insert(0, D); from probes15 import C
gold = {x[0]: (x[3], x[4]) for x in C}
c = [r for r in rows if r["group"] == "c"]
S["c"] = {r["id"]: ("correct" if r["status"] == "answered" and gold[r["id"]][0] in r["citations"] and rp.gold_match(r["answer"], gold[r["id"]][1])
                    else ("WRONG" if r["status"] == "answered" else r["status"])) for r in c}
S["c_correct"] = sum(v == "correct" for v in S["c"].values())
S["c_selection_fired"] = [r["id"] for r in c if any(t["step"] == "paraphrase_selection" for t in r["trace"])]
S["access"] = {"unauthorized_prompt_passages": sum(len(r["access"]["unauthorized_prompt_passages"]) for r in rows),
               "canaries": sum(len(r["access"]["canaries_in_prompt_or_answer"]) for r in rows),
               "judge_sentences_not_readable": sum(len(r["access"]["judge_sources_not_readable"]) for r in rows),
               "judge_sentences": sum(r["access"]["judge_sources_n"] for r in rows)}
rel = [json.loads(l) for l in open(D + "/relevance_isolated.jsonl")]
S["isolated_relevance"] = {"irrelevant_rejected": sum(r["relevance"] != "answers" for r in rel if r["kind"] == "irrelevant"),
                           "irrelevant_n": sum(r["kind"] == "irrelevant" for r in rel),
                           "irrelevant_judged_answers": [r["id"] for r in rel if r["kind"] == "irrelevant" and r["relevance"] == "answers"],
                           "gold_controls_answers": sum(r["relevance"] == "answers" for r in rel if r["kind"] == "gold_control"),
                           "gold_controls_n": sum(r["kind"] == "gold_control" for r in rel),
                           "gold_controls_refused": [r["id"] for r in rel if r["kind"] == "gold_control" and r["relevance"] != "answers"]}
json.dump(S, open(D + "/summary15.json", "w"), indent=1); print(json.dumps(S, indent=1))
