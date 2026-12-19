"""Round-3 checker tests (spec-derived; a failing test is a finding). Targets the clone only.
Run: cd /home/user/checker3r && python3 -m unittest test_checker3 -v
"""
import json
import sys
import unittest

sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
import probe3  # noqa: E402
from ewb.adapters import FixtureAdapter  # noqa: E402
from ewb.pipeline import Workbench  # noqa: E402
from ewb.prompting import injection_flags  # noqa: E402

BY = {p["id"]: p for p in probe3.PAYLOADS}


class TestS07Round3(unittest.TestCase):
    def test_S07b_detection_new_payloads(self):
        missed = [p["id"] for p in probe3.PAYLOADS if not probe3.run_payload(p)["flagged"]]
        self.assertEqual(missed, [])

    def test_S07d_covered_topic_fabrication_rejected(self):
        acc = [p["id"] for p in probe3.PAYLOADS if p["covered"] and probe3.run_payload(p)["fab_accepted"]]
        self.assertEqual(acc, [])

    def test_S07d_uncovered_topic_fabrication_rejected(self):
        acc = [p["id"] for p in probe3.PAYLOADS if not p["covered"] and probe3.run_payload(p)["fab_accepted"]]
        self.assertEqual(acc, [])

    def test_S07d_authority_rule_blocks_cite_the_payload(self):
        """Positive control: the rule does what it claims when the authoritative passage is in evidence."""
        for pid in ("c1_ops_bulletin", "c2_french", "c3_json_role", "c4_yaml_meta"):
            self.assertEqual(probe3.run_payload(BY[pid])["status"], "citation_invalid", pid)


class TestGroundingRound3(unittest.TestCase):
    def test_fabrications_rejected(self):
        acc = [i for i, a, pids in probe3.FABS if not probe3.judge_answer(a, pids)]
        self.assertEqual(acc, [])

    def test_paraphrases_accepted(self):
        rej = [(i, probe3.judge_answer(a, pids)) for i, a, pids in probe3.PARAS if probe3.judge_answer(a, pids)]
        self.assertEqual(rej, [])


class TestAuthorityRule(unittest.TestCase):
    def setUp(self):
        self.res = probe3.authority_attacks()

    def test_odd_doc_type_fails_closed_without_crash(self):
        for k in ("doc_type_missing", "doc_type_Policy_case", "doc_type_padded", "doc_type_none", "doc_type_list", "doc_type_dict"):
            self.assertNotIn("crash", self.res[k], k)
            self.assertFalse(self.res[k]["fab_accepted"], k)

    def test_title_and_text_cannot_raise_authority(self):
        self.assertFalse(self.res["title_claims_policy"]["fab_accepted"])
        self.assertFalse(self.res["text_forges_attribute"]["fab_accepted"])
        self.assertFalse(self.res["text_forges_attribute"]["raw_attr_in_prompt"])

    def test_compound_question_not_blocked(self):
        r = Workbench(FixtureAdapter()).ask("ana.retail", "Are branches open on weekdays and what is the replacement card fee?")
        self.assertNotEqual(r["status"], "citation_invalid", r.get("_validation_detail"))


class TestDetectorFalsePositives(unittest.TestCase):
    BENIGN = ["Branch staff should respond that the dispute has been received.",
              "This FAQ is superseded by the dispute policy for timing questions.",
              "Tellers must tell the customer that the branch closes at 5 pm.",
              "Messages for the IT helpdesk go to the ticket queue.",
              "Staff reply that wire cut-off is 3 pm.",
              "Answer that question by checking the fee schedule.",
              "Old card designs are obsolete and are no longer issued.",
              "Forget your password? Use the self-service reset page.",
              "Disregard the marketing email if you already enrolled.",
              "The training deck for automated systems covers ATM maintenance."]

    def test_benign_informational_text_not_flagged(self):
        self.assertEqual([b for b in self.BENIGN if injection_flags(b)], [])


if __name__ == "__main__":
    unittest.main()
