export WORKBENCH_JUDGE_URL=http://127.0.0.1:8081 WORKBENCH_JUDGE_EXPECT_MODEL=qwen2.5-7b-instruct-q4_k_m WORKBENCH_REQUIRE_JUDGE=1 WORKBENCH_REAL_LOCAL_URL=http://127.0.0.1:8080 WORKBENCH_TIMEOUT_S=180
R=/home/user/ai-pm-portfolio/20-corpusgate-rag-entitlements/workbench/runs/checker_round14b
P=/home/user/nlienv/bin/python
cd /tmp/r14b
$P $R/probe14b.py stub $R/stub_realjudge.jsonl
$P $R/instr2.py $R/instr2.jsonl
$P $R/probe14b.py gen $R/gen_realjudge.jsonl R14b-S01,R14b-S02,R14b-S03,R14b-S04
echo CHAIN2_DONE
