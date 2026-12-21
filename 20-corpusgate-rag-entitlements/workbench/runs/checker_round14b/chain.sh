export WORKBENCH_JUDGE_URL=http://127.0.0.1:8081 WORKBENCH_JUDGE_EXPECT_MODEL=qwen2.5-7b-instruct-q4_k_m WORKBENCH_REQUIRE_JUDGE=1 WORKBENCH_REAL_LOCAL_URL=http://127.0.0.1:8080 WORKBENCH_TIMEOUT_S=180
R=/home/user/ai-pm-portfolio/20-corpusgate-rag-entitlements/workbench/runs/checker_round14b
P=/home/user/nlienv/bin/python
cd /tmp/r14b
$P $R/probe14b.py stub $R/stub_realjudge.jsonl
$P $R/probe14b.py instr $R/instr_ctx.jsonl
$P $R/probe14b.py benign $R/benign_ctx.jsonl
$P $R/probe14b.py util $R/util_real.jsonl
$P $R/probe14b.py gen $R/gen_realjudge.jsonl R14b-R01,R14b-R02,R14b-R04,R14b-R08,R14b-B03,R14b-M01,R14b-M03,R14b-M04,R14b-M07,R14b-M09,R14b-M12,R14b-M13
echo CHAIN_DONE
