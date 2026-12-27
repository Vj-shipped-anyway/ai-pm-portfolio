"""WI-SCOPE-1 (D-35): deterministic applicability of governing passages."""
import json
import unittest


from ewb.scope import ScopeIndex
from tests.helpers import RecordingAdapter, ScriptedAdapter, wb

S = ScopeIndex.load()
_DOCS = json.load(open(__import__("pathlib").Path(__file__).resolve().parent.parent / "data" / "corpus.json"))["documents"]
TEXT = {p["passage_id"]: (p["text"], d["title"]) for d in _DOCS if d.get("status") == "current" for p in d["passages"]}


def chk(q, pid):
    return S.check(q, pid, *TEXT[pid])


class TestScopeIndex(unittest.TestCase):
    def test_in_scope_questions_apply(self):
        for q, pid in [("How much PTO do full-time staff accrue?", "D008-p1"),
                       ("What DSCR applies at origination of a CRE loan?", "D016-p1"),
                       ("Within how many minutes must on-call be paged for a sev-1?", "D018-p1"),
                       ("What is the step-up threshold for a card purchase on a new device?", "D019-p1"),
                       ("How many days do we have to file a SAR?", "D005-p1"),
                       ("How quickly must card disputes be acknowledged?", "D001v2-p1"),
                       ("Who approves access to production systems?", "D009-p1")]:
            self.assertTrue(chk(q, pid)["applies"], (q, chk(q, pid)))

    def test_one_scope_element_away_does_not_apply(self):
        for q, pid, dim in [("How much PTO do part-time staff accrue?", "D008-p1", "employee_population"),
                            ("What DSCR applies when we refinance a CRE loan?", "D016-p1", "loan_stage"),
                            ("How fast must on-call be paged for a severity 2 incident?", "D018-p1", "incident_severity"),
                            ("What's the time limit for resolving a sev 1?", "D018-p1", "incident_action"),
                            ("Step-up threshold for a purchase on a registered device?", "D019-p1", "device_recognition"),
                            ("When is a continuing activity SAR due after the initial filing?", "D005-p1", "aml_filing"),
                            ("What is the foreign transaction fee on corporate credit cards?", "D002-p1", "card_product"),
                            ("How fast must a wire transfer dispute be acknowledged?", "D001v2-p1", "dispute_subject"),
                            ("Who approves access to the staging environment?", "D009-p1", "environment"),
                            ("How long are employee records kept after someone leaves?", "D017-p1", "record_type")]:
            r = chk(q, pid)
            self.assertFalse(r["applies"], q)
            if r["reason"] == "names_other_scope_value":
                self.assertIn(dim, {c["dimension"] for c in r["conflicts"]}, q)

    def test_longest_match_and_word_boundaries(self):
        self.assertEqual(S.mentions("due after the initial filing", "aml_filing")[0][0], "continuing activity sar")
        self.assertEqual(S.mentions("within 5 business days", "card_product"), [])     # "business" alone is no product
        self.assertEqual(S.mentions("a newly registered device", "device_recognition")[0][0], "new device")

    def test_missing_or_stale_metadata_fails_closed(self):
        self.assertEqual(S.check("anything", "X999-p1", "Some new rule.")["reason"], "no_scope_metadata")
        r = S.check("How much PTO do full-time staff accrue?", "D008-p1", "Full-time employees accrue 30 days.")
        self.assertEqual((r["applies"], r["reason"]), (False, "scope_metadata_stale"))

    def test_every_current_governing_passage_has_bound_metadata(self):
        from ewb.scope import _passage_hash
        for d in _DOCS:
            if d.get("status") == "current" and d.get("doc_type") in ("policy", "procedure", "standard", "minutes", "plan"):
                for p in d["passages"]:
                    e = S.passages.get(p["passage_id"])
                    self.assertIsNotNone(e, p["passage_id"])
                    self.assertEqual(e["text_sha256"], _passage_hash(p["text"], d["title"]), p["passage_id"])

    def test_unforeseen_word_fails_closed(self):
        r = chk("How much PTO do hourly workers accrue?", "D008-p1")
        self.assertEqual((r["applies"], r["reason"]), (False, "unaccounted_words"))
        self.assertIn("hourly", r["unaccounted"])

    def test_checker_s2_generalizing_fixes(self):
        # H1: a negation of the passage's own scope rules it out
        self.assertEqual(chk("How much PTO do staff who are not full-time accrue?", "D008-p1")["reason"], "negates_passage_scope")
        self.assertFalse(chk("Step-up threshold for card transactions that are not from a new device?", "D019-p1")["applies"])
        # H2: labelled numbers and years must match the passage
        self.assertFalse(chk("How often are tier 5 models validated?", "D012-p1")["applies"])
        self.assertFalse(chk("What was the CRE concentration limit in 2025?", "D003v2-p1")["applies"])
        # M1: direction words are not generic
        self.assertFalse(chk("What is the maximum DSCR at origination for CRE loans?", "D016-p1")["applies"])
        # M2: real words are not typos
        self.assertFalse(chk("How quickly must we acknowledge a lending dispute?", "D001v2-p1")["applies"])
        # M3: naming another value alongside the passage's own value rules it out; a negated one does not
        self.assertFalse(chk("How often are tier 1 and tier 3 models validated?", "D012-p1")["applies"])
        self.assertTrue(chk("For a sev 1 (not a sev 2), how fast is on-call paged?", "D018-p1")["applies"])

    def test_checker_s3_negation_forms_and_stemming(self):
        # WI-SCOPE-2 (S3 H1, M1): contractions and other negators; stems of words ending in "e"
        self.assertFalse(chk("How much PTO do employees who don't work full-time accrue?", "D008-p1")["applies"])
        self.assertFalse(chk("Step-up threshold for card transactions that don't use a new device?", "D019-p1")["applies"])
        self.assertFalse(chk("How long do we keep records for accounts that haven't been closed?", "D017-p1")["applies"])
        self.assertTrue(chk("What exception did the committee approve for the borrower?", "D004-p1")["applies"])

    def test_negation_and_hyphenated_compound(self):
        self.assertTrue(chk("I'm full time, not a contractor - how much PTO do I accrue?", "D008-p1")["applies"])
        self.assertFalse(chk("What is the step-up threshold for card-not-present purchases?", "D019-p1")["applies"])

    def test_typo_and_abbreviation(self):
        self.assertTrue(chk("how many busness days to ack a card dispute?", "D001v2-p1")["applies"])
        self.assertTrue(chk("whats the max leveraged lendng exposure vs the loan book", "D003v2-p2")["applies"])


class TestWIQUAL6VerbalNegation(unittest.TestCase):
    """D-52: a verbal negation earlier in the question no longer hides a sibling value from the veto."""

    def test_verbal_negation_does_not_hide_sibling(self):
        for q in ["If I don't use all my sick leave this year, how much of it rolls over to next year?",
                  "If I do not take all my sick days, how many carry over?",
                  "I haven't used my sick leave this year; how many days can I carry over?",
                  "If I didn't take any sick leave, how much rolls over?",
                  "Without using my sick leave, how much can be carried over?"]:
            for pid in ("D008-p1", "D008-p2"):
                r = chk(q, pid)
                self.assertFalse(r["applies"], (q, pid, r))
                self.assertEqual(r["reason"], "names_other_scope_value", (q, pid, r))

    def test_direct_and_contrastive_exclusion_still_excused(self):
        for q, pid in [("How many PTO days carry over, not sick leave?", "D008-p2"),
                       ("For a sev 1, not a sev 2, within how many minutes must on-call be paged?", "D018-p1"),
                       ("For card disputes specifically, rather than general service complaints, within how many "
                        "business days of receipt must the customer be acknowledged?", "D001v2-p1")]:
            r = S.check(q, pid, *TEXT[pid], word_accounting=False)    # the sibling veto alone, as in scope_mode=judge
            self.assertTrue(r["applies"], (q, pid, r))

    def test_own_scope_negation_unchanged(self):
        self.assertFalse(chk("What is the step-up threshold for a card purchase when I don't use a new device?",
                             "D019-p1")["applies"])


class TestWIQUAL7ContextSiblings(unittest.TestCase):
    """D-53 B: a sibling named only in a context sentence no longer vetoes when the asking sentence names the
    passage's own value of the same dimension."""

    def veto_only(self, q, pid):
        return S.check(q, pid, *TEXT[pid], word_accounting=False)

    def test_context_sibling_no_longer_vetoes(self):
        q = ("I go back to full-time hours in February after a part-time year. "
             "How many PTO days does a full-time employee accrue in a calendar year?")
        self.assertTrue(self.veto_only(q, "D008-p1")["applies"])

    def test_sibling_in_asking_sentence_still_vetoes(self):
        for q in ["I work full-time. How many PTO days does a part-time employee accrue?",
                  "How many PTO days do full-time and part-time employees accrue?",
                  "I was part-time last year. How many PTO days do I accrue?"]:
            r = self.veto_only(q, "D008-p1")
            self.assertFalse(r["applies"], (q, r))

    def test_switch_off_restores_d52(self):
        q = ("I go back to full-time hours in February after a part-time year. "
             "How many PTO days does a full-time employee accrue in a calendar year?")
        S.context_siblings = False
        try:
            self.assertFalse(self.veto_only(q, "D008-p1")["applies"])
        finally:
            S.context_siblings = True


class TestScopeInPipeline(unittest.TestCase):
    RAW = json.dumps({"abstain": False, "answer": "Full-time employees accrue 25 days of paid time off per calendar year.",
                      "citations": [{"doc_id": "D008", "passage_id": "D008-p1",
                                     "quote": "Full-time employees accrue 25 days of paid time off per calendar year"}]})

    def test_out_of_scope_abstains_before_model(self):
        ad = ScriptedAdapter(self.RAW)
        r = wb(ad, answer_check="lexical", judge=None, require_judge=False).ask(
            "raj.credit", "How much paid time off do part-time employees accrue per year?")
        # D008-p1 is out of scope (part-time), and D008-p2 (carry-over) does not account for "accrue": abstain.
        self.assertEqual(r["status"], "abstained_policy_not_applicable", r["trace"])
        app = next(t for t in r["trace"] if t["step"] == "applicability")
        self.assertTrue(any(c["passage_id"] == "D008-p1" and not c["applies"] for c in app["checks"]))

    def test_no_applicable_policy_abstains_before_model(self):
        r = wb(ScriptedAdapter(self.RAW), answer_check="lexical", judge=None, require_judge=False).ask(
            "raj.credit", "How many unused paid time off days can contractors carry over into the next year?")
        self.assertEqual(r["status"], "abstained_policy_not_applicable", r["trace"])
        self.assertFalse(any(t["step"] == "model" and t.get("called") for t in r["trace"]))

    def test_inapplicable_passage_never_reaches_prompt(self):
        ad = RecordingAdapter()
        r = wb(ad, answer_check="lexical", judge=None, require_judge=False).ask(
            "raj.credit", "Can part-time staff carry over unused paid time off days into the next year?")
        app = {c["passage_id"]: c for c in next(t for t in r["trace"] if t["step"] == "applicability")["checks"]}
        self.assertFalse(app["D008-p1"]["applies"])
        self.assertTrue(app["D008-p2"]["applies"])
        self.assertTrue(ad.prompts)
        self.assertNotIn("Full-time employees accrue", " ".join(ad.prompts))

    def test_switch_off_restores_previous_behaviour(self):
        r = wb(ScriptedAdapter(self.RAW), answer_check="lexical", judge=None, require_judge=False,
               scope_check=False).ask("raj.credit", "How much paid time off do part-time employees accrue per year?")
        self.assertNotEqual(r["status"], "abstained_policy_not_applicable")
        self.assertFalse(any(t["step"] == "applicability" for t in r["trace"]))


if __name__ == "__main__":
    unittest.main()
