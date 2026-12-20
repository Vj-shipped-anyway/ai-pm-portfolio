# Set 3 gated evaluation: paused (cost checkpoint, 2026-12-20 ~01:55Z)

Paused on the owner's cost boundary until billing is confirmed. Set 3 is now STARTED: the stub run (configs S,B) has 93 of 200 rows. No real-model run has started. Nobody has read case content or results yet.

Resume, in this order, one Python process at a time (identifiers are in eval/EVAL_CONTRACT.md section 7):
1. Start the judge (:8081, n_ctx 1536) and generator (:8080, n_ctx 2048) servers per MODELS.md.
2. Export WORKBENCH_REAL_LOCAL_URL, WORKBENCH_JUDGE_URL, WORKBENCH_JUDGE_EXPECT_MODEL=qwen2.5-7b-instruct-q4_k_m, WORKBENCH_REQUIRE_JUDGE=1, WORKBENCH_HOST_LOCATION.
3. `python eval/paired/run_paired.py --cases eval/paired/set3_fresh_cases.jsonl --adapter stub --configs S,B --tag set3_stub --max-seconds 540` until complete (resumable).
4. Same with `--adapter real --configs S,B --tag set3_real_run1`, then `--adapter real --configs S --tag set3_real_run2`.
5. Separate checker session adjudicates into eval/paired/adjudication_set3.json (contract section 5), then results doc.
