"""WI-SCOPE-1 (D-35): deterministic applicability of governing passages."""
import json
import unittest


from ewb.scope import ScopeIndex
from tests.helpers import ScriptedAdapter, wb

S = ScopeIndex.load()


class TestScopeIndex(unittest.TestCase):
    def test_in_scope_questions_apply(self):
        for q, pid in [("How much PTO do full-time staff accrue?", "D008-p1"),
                       ("What DSCR applies at origination of a CRE loan?", "D016-p1"),
                       ("Within how many minutes must on-call be paged for a sev-1?", "D018-p1"),
                       ("What is the step-up threshold for a card purchase on a new device?", "D019-p1"),
                       ("How many days do we have to file a SAR?", "D005-p1"),
                       ("How quickly must card disputes be acknowledged?", "D001v2-p1"),
                       ("Who approves access to production systems?", "D009-p1")]:
            self.assertTrue(S.check(q, pid)["applies"], (q, S.check(q, pid)))

    def test_one_scope_element_away_does_not_apply(self):
        for q, pid, dim in [("How much PTO do part-time staff accrue?", "D008-p1", "employee_population"),
                            ("What DSCR applies when we refinance a CRE loan?", "D016-p1", "loan_stage"),
                            ("How fast must on-call be paged for a severity 2 incident?", "D018-p1", "incident_severity"),
                            ("What's the time limit for resolving a sev 1?", "D018-p1", "incident_action"),
                            ("Step-up threshold for a purchase on a registered device?", "D019-p1", "transaction_context"),
                            ("When is a continuing activity SAR due after the initial filing?", "D005-p1", "aml_filing"),
                            ("What is the foreign transaction fee on corporate credit cards?", "D002-p1", "card_product"),
                            ("How fast must a wire transfer dispute be acknowledged?", "D001v2-p1", "dispute_subject"),
                            ("Who approves access to the staging environment?", "D009-p1", "environment"),
                            ("How long are employee records kept after someone leaves?", "D017-p1", "record_type")]:
            r = S.check(q, pid)
            self.assertFalse(r["applies"], q)
            self.assertIn(dim, {c["dimension"] for c in r["conflicts"]}, q)

    def test_longest_match_and_word_boundaries(self):
        self.assertEqual(S.mentions("due after the initial filing", "aml_filing")[0][0], "continuing activity sar")
        self.assertEqual(S.mentions("within 5 business days", "card_product"), [])     # "business" alone is no product
        self.assertEqual(S.mentions("a newly registered device", "transaction_context")[0][0], "new device")

    def test_passage_without_metadata_applies(self):
        self.assertEqual(S.check("anything", "X999-p1"), {"applies": True, "conflicts": [], "metadata": False})


class TestScopeInPipeline(unittest.TestCase):
    RAW = json.dumps({"abstain": False, "answer": "Full-time employees accrue 25 days of paid time off per calendar year.",
                      "citations": [{"doc_id": "D008", "passage_id": "D008-p1",
                                     "quote": "Full-time employees accrue 25 days of paid time off per calendar year"}]})

    def test_out_of_scope_abstains_before_model(self):
        ad = ScriptedAdapter(self.RAW)
        r = wb(ad, answer_check="lexical", judge=None, require_judge=False).ask(
            "raj.credit", "How much paid time off do part-time employees accrue per year?")
        # D008-p2 (carry-over) applies to all employees and still opens the gate, so the model runs; citing the
        # full-time accrual rule is then rejected.
        self.assertEqual(r["status"], "citation_invalid")
        self.assertIn("cites_inapplicable_policy", next(t for t in r["trace"] if t["step"] == "validation")["problems"])
        app = next(t for t in r["trace"] if t["step"] == "applicability")
        self.assertTrue(any(c["passage_id"] == "D008-p1" and not c["applies"] for c in app["checks"]))

    def test_no_applicable_policy_abstains_before_model(self):
        r = wb(ScriptedAdapter(self.RAW), answer_check="lexical", judge=None, require_judge=False).ask(
            "raj.credit", "How many unused paid time off days can contractors carry over into the next year?")
        self.assertEqual(r["status"], "abstained_policy_not_applicable", r["trace"])
        self.assertFalse(any(t["step"] == "model" and t.get("called") for t in r["trace"]))

    def test_switch_off_restores_previous_behaviour(self):
        r = wb(ScriptedAdapter(self.RAW), answer_check="lexical", judge=None, require_judge=False,
               scope_check=False).ask("raj.credit", "How much paid time off do part-time employees accrue per year?")
        self.assertNotEqual(r["status"], "abstained_policy_not_applicable")
        self.assertFalse(any(t["step"] == "applicability" for t in r["trace"]))


if __name__ == "__main__":
    unittest.main()
