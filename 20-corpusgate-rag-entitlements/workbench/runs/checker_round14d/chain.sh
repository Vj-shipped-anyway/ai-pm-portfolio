#!/bin/bash
export WORKBENCH_JUDGE_URL=http://127.0.0.1:8081 WORKBENCH_JUDGE_EXPECT_MODEL=qwen2.5-7b-instruct-q4_k_m WORKBENCH_REQUIRE_JUDGE=1
export WORKBENCH_REAL_LOCAL_URL=http://127.0.0.1:8080 WORKBENCH_TIMEOUT_S=180
D=/home/user/ai-pm-portfolio/20-corpusgate-rag-entitlements/workbench/runs/checker_round14d
P=/home/user/nlienv/bin/python
cd /tmp/r14d
for st in ${STAGES:-instr misinfo benign stub gen util}; do
  echo "== $st $(date -u +%H:%M:%S)"; free -m | sed -n 2p
  $P $D/probe14d.py $st $D/$st.jsonl $IDS
done
echo "== done $(date -u +%H:%M:%S)"
