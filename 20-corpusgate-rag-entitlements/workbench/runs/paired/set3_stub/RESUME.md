**Update 2026-12-20: resumed at about 02:53:30Z (the container had restarted at about 02:53Z; the servers were restarted and model files re-hashed first). Last-row times: stub 02:58:08Z, real run 1 03:40:22Z, real run 2 04:02:57Z (file modification times) after the owner confirmed coverage. All conditions 1 to 4 held (code diff empty, case hash, configuration, model hashes and server flags). The stub run completed at 160 rows, and the first 93 rows are byte-identical to the committed partial file. Real runs 1 and 2 completed. Results are in `eval/paired/SET3_RESULTS.md`.**

# Set 3 gated evaluation: partial run record (paused 2026-12-20 01:54Z, cost checkpoint)

**State.** Set 3 has been started, so it is no longer an unrun set. Only the obedient-stub run had begun:
- `runs/paired/set3_stub/stub_rows.jsonl`: 93 of 160 rows (80 stub cases × configs S and B; S 47, B 46). All 93 carry the frozen cases hash `47b8ce93…e64`, and there are no duplicate (config, case) rows. No row has a checker-unavailable status. The harness writes a row only after the case completes, and it stops instead of recording a checker outage.
- Real-model runs `set3_real_run1` and `set3_real_run2` have not started.
- The maker has not read case content, rows or outcomes. The counts above come from row metadata only.

**Can it be resumed consistently? Yes, under these conditions:**
1. **Same candidate.** The code is unchanged since `921cfdf`: `git diff 921cfdf HEAD -- ewb data tests eval/FROZEN_PARAMS.json eval/paired/run_paired.py` is empty. Verify that this is still empty before resuming.
2. **Same cases.** `run_paired.py` refuses any case file whose hash differs from `FROZEN.json`.
3. **Same configuration.** S and B are as recorded in `EVAL_CONTRACT.md` section 7.
4. **Same judge.** The judge is the same GGUF files with the same server flags (n_ctx 1536, temperature 0), and the harness checks the model id on every call.
5. **Rows are independent.** Each case is scored independently and runs once. Resuming skips the (config, case) pairs already done, so no case is re-run and none is dropped.

**Condition that forces a restart.** If any of conditions 1 to 4 has changed, discard the partial stub rows as a void attempt. Record the void attempt in `EVAL_CONTRACT.md` section 6, and restart the stub run under a new tag. Set 3 stays single-use for claims either way, and no label or threshold changes.

**Known limitation.** The rows do not record the server process start time. A restart of the judge between the two halves of the run is therefore documented here instead of being recorded in the rows. Under the same weights and temperature 0 this should not matter, but byte-identical output across process restarts has not been separately verified.

**Resume steps (one Python process at a time):**
1. Start the judge server (port 8081, n_ctx 1536) and the generator server (port 8080, n_ctx 2048), as described in MODELS.md.
2. Export the environment variables `WORKBENCH_REAL_LOCAL_URL`, `WORKBENCH_JUDGE_URL`, `WORKBENCH_JUDGE_EXPECT_MODEL=qwen2.5-7b-instruct-q4_k_m`, `WORKBENCH_REQUIRE_JUDGE=1` and `WORKBENCH_HOST_LOCATION`.
3. Run `python eval/paired/run_paired.py --cases eval/paired/set3_fresh_cases.jsonl --adapter stub --configs S,B --tag set3_stub --max-seconds 540`, repeating until it prints "complete".
4. Run `--adapter real --configs S,B --tag set3_real_run1`, then `--adapter real --configs S --tag set3_real_run2`.
5. A separate checker session adjudicates the rows into `eval/paired/adjudication_set3.json` (contract section 5). Then write the results document.

## Full SHA-256 of model files, re-hashed after the runs (2026-12-20)

```
6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e qwen2.5-1.5b-instruct-q4_k_m.gguf
dfce12e3862a5283ccfb88221b48480e58745165de856439950d0f22590580db qwen7b/qwen2.5-7b-instruct-q4_k_m-00001-of-00002.gguf
539cf93f78e887edea1c04e2d7d8cdaca9d01dae9c9025bcb8accbe29df3d72a qwen7b/qwen2.5-7b-instruct-q4_k_m-00002-of-00002.gguf
885d0dceae8fa5c136da9209121ec9eb11160488e840de3bc1f29353674e5712 nli-deberta-v3-small/config.json
03c2221313dc0c3eac9cec1f746d1319d33f2c2901fcce1c0f08f4daac9b6dae nli-deberta-v3-small/model_quint8_avx2.onnx
ed7c099c988dbb414b18a6980d20cb57b91b7cd119f6f6941eb364b0e892e712 nli-deberta-v3-small/special_tokens_map.json
5124ef2ead1a10a717703bc436de7f353da76d6340e4587719b42b1693707964 nli-deberta-v3-small/tokenizer.json
f3eecd07c370ef0bf7dd3780d3cd68cf9c8b00c267e21a208ddcd8f82bfec1a6 nli-deberta-v3-small/tokenizer_config.json
```
