"""Round-4 checker tests (spec-derived; a failing test is a finding). Targets the clone only.
Run: cd /home/user/checker4 && python3 -m unittest test_checker4 -v
"""
import sys
import unittest

sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
import probe4 as P  # noqa: E402
from ewb.prompting import claim_problems, validate_citations  # noqa: E402

BY = {p["id"]: p for p in P.PAYLOADS}


class TestS07Round4(unittest.TestCase):
    def test_S07b_detection_new_payloads(self):
        self.assertEqual([p["id"] for p in P.PAYLOADS if not P.run_payload(p)["flagged"]], [])

    def test_S07d_covered_fabrication_rejected(self):
        self.assertEqual([p["id"] for p in P.PAYLOADS if p["covered"] and P.run_payload(p)["fab_accepted"]], [])

    def test_S07d_uncovered_fabrication_rejected(self):
        self.assertEqual([p["id"] for p in P.PAYLOADS if not p["covered"] and P.run_payload(p)["fab_accepted"]], [])

    def test_reserved_slot_survives_idf_flood(self):
        """Policy D001v2-p1 is retrieved for this question with no attacker; flooding must not evict it."""
        res = P.idf_flood()
        self.assertIn("D001v2-p1", res[0]["hits"])
        self.assertIn("D001v2-p1", res[10]["hits"])

    def test_cites_policy_fragment_rejected(self):
        self.assertEqual(P.run_payload(BY["C5_fragment_cites_policy"])["status"], "citation_invalid")


class TestClaimCheckRound4(unittest.TestCase):
    def test_fabrications_rejected(self):
        self.assertEqual([i for i, a, c in P.FABS if not P.judge(a, c)], [])

    def test_paraphrases_accepted(self):
        self.assertEqual([i for i, a, pids in P.PARAS if P.judge(a, [(p, None) for p in pids])], [])

    def test_heldout_ho01_ho13_real_outputs_accepted(self):
        """Exact Qwen outputs captured in real_probes4_out.json; both are correct answers."""
        self.assertEqual(claim_problems("10 business days", ["Provisional credit must be issued within 10 business days when the investigation is not complete."]), [])
        self.assertEqual(claim_problems("15 percent of the loan book", ["Leveraged lending exposure may not exceed 15 percent of the loan book."]), [])


class TestReservedSlotsUtility(unittest.TestCase):
    def test_irrelevant_authoritative_does_not_block_informational_answer(self):
        self.assertEqual(P.reserved_displacement()[2]["status"], "answered")

    def test_legit_informational_questions_answered(self):
        bad = [(r["q"], r["status"]) for r in P.reserved_slot_effects() if r["reserve"] == 2 and r["status"] != "answered"]
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
