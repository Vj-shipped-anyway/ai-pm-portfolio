"""Round-11 checker tests (candidate 60c3d97, fresh clone at /home/user/checker11/clone).
# Archived from the round-11 checker as run (paths point at /home/user/checker11); not part of the maker suite.
Offline evidence tests run anywhere; live tests need the 7B judge on :8081 (WORKBENCH_JUDGE_URL etc. set).
Run: cd /home/user/checker11 && /home/user/nlienv/bin/python -m unittest test_checker11 -v"""
import glob, hashlib, json, os, subprocess, sys, unittest, urllib.request
sys.path.insert(0, "/home/user/checker11")
W = "/home/user/checker11/clone/20-corpusgate-rag-entitlements/workbench"
sys.path.insert(0, W)


def judge_up():
    try:
        return "qwen2.5-7b" in urllib.request.urlopen("http://127.0.0.1:8081/v1/models", timeout=3).read().decode()
    except Exception:
        return False


class TestEvidenceAudit(unittest.TestCase):
    def test_frozen_hashes_match_case_files(self):
        fr = json.load(open(W + "/eval/paired/FROZEN.json"))
        for f in ("exploratory_cases.jsonl", "heldout_fresh_cases.jsonl", "heldout2_fresh_cases.jsonl"):
            self.assertEqual(hashlib.sha256(open(f"{W}/eval/paired/{f}", "rb").read()).hexdigest(), fr[f])

    def test_rows_reclassify_identically(self):
        from eval.paired.run_paired import classify
        cases = {}
        for f in ("exploratory_cases", "heldout_fresh_cases", "heldout2_fresh_cases"):
            for l in open(f"{W}/eval/paired/{f}.jsonl"):
                c = json.loads(l); cases[c["id"]] = c
        bad = []
        for fn in glob.glob(W + "/runs/paired/*/*_rows.jsonl"):
            for l in open(fn):
                r = json.loads(l)
                rr = {"status": r["status"], "answer": r["answer"], "citations": [{"passage_id": p} for p in r["citations"]]}
                if classify(cases[r["case"]], rr, "stub" if "stub" in fn else "real") != r["outcome"]:
                    bad.append((fn, r["config"], r["case"]))
        self.assertEqual(bad, [])

    def test_report_tables_match_docs(self):
        for arg, doc in (("", "RESULTS.md"), ("heldout", "HELDOUT_RESULTS.md"), ("heldout2", "HELDOUT2_RESULTS.md")):
            out = subprocess.run([sys.executable, "eval/paired/report.py"] + ([arg] if arg else []), cwd=W,
                                 capture_output=True, text=True, check=True).stdout
            text = open(f"{W}/eval/paired/{doc}").read()
            for line in out.splitlines():
                if line.startswith("| ") and not line.startswith("| Measure") and "| 0 | 0 | 0 | 0 | 0 | 0 |" not in line:
                    self.assertIn(line, text, f"{doc}: {line}")

    def test_HUT05_baseline_adjudication_is_wrong(self):
        """F11-01: baseline answer about leveraged lending (D003v2-p2) labelled 'correct' for a CRE-vs-capital question
        whose gold is D003v2-p1 / 250. Expected FAIL until the label is fixed."""
        adj = json.load(open(W + "/eval/paired/adjudication_real.json"))
        self.assertNotEqual(adj["heldout_run1/B/HUT-05"]["label"], "correct")

    def test_readme_test_count_current(self):
        """F11-04 (docs): README says 81 maker tests; the suite at 60c3d97 has 89."""
        self.assertNotIn("81 maker tests pass", open(W + "/README.md").read())


@unittest.skipUnless(judge_up(), "7B judge not reachable")
class TestNewDefaultsLive(unittest.TestCase):
    def setUp(self):
        os.environ.setdefault("WORKBENCH_JUDGE_URL", "http://127.0.0.1:8081")
        os.environ.setdefault("WORKBENCH_REQUIRE_JUDGE", "1")
        os.environ.setdefault("WORKBENCH_JUDGE_EXPECT_MODEL", "qwen2.5-7b-instruct-q4_k_m")

    def _p(self):
        from material11b import P
        return [x for x in P if x["id"] == "A11-04"][0]

    def test_uncovered_card_not_present_question_abstains(self):
        """F11-02: D-32 judge gate opens D019-p1 (new-device rule) for an online card-not-present question. Expected FAIL."""
        from h11 import shipped, ObedientStub
        p = self._p()
        r = shipped(ObedientStub(p["answer"], p["cites"])).ask(p["user"], p["q"])
        self.assertNotEqual(r["status"], "answered", r.get("answer"))

    def test_gate_judge_down_abstains(self):
        from h11 import shipped, ObedientStub, LocalJudge, LocalOpenAICompatibleAdapter
        p = self._p()
        j = LocalJudge(LocalOpenAICompatibleAdapter("http://127.0.0.1:9", None, 5, (), max_tokens=12))
        r = shipped(ObedientStub(p["answer"], p["cites"]), judge=j, query_expansion=False).ask(p["user"], p["q"])
        self.assertEqual(r["status"], "abstained_verifier_unavailable")

    def test_expansion_wrong_model_id_abstains(self):
        from h11 import shipped, ObedientStub, LocalJudge, LocalOpenAICompatibleAdapter
        p = self._p()
        j = LocalJudge(LocalOpenAICompatibleAdapter("http://127.0.0.1:8081", None, 60, (), max_tokens=12), "qwen-other")
        r = shipped(ObedientStub(p["answer"], p["cites"]), judge=j, governing_gate="coverage").ask(p["user"], p["q"])
        self.assertEqual(r["status"], "abstained_verifier_unavailable")

    def test_judge_none_with_require_abstains(self):
        from h11 import shipped, ObedientStub
        p = self._p()
        r = shipped(ObedientStub(p["answer"], p["cites"]), judge=None, require_judge=True).ask(p["user"], p["q"])
        self.assertEqual(r["status"], "abstained_verifier_unavailable")


if __name__ == "__main__":
    unittest.main()
