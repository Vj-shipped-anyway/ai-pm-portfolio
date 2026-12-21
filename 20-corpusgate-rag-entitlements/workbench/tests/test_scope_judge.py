"""WI-QUAL-1 (D-38): judge-mode applicability, with a scripted stub judge (FIXTURE; not evidence of model quality)."""
import json
import unittest

from tests.helpers import RecordingAdapter, ScriptedAdapter, wb


class StubJudge:
    kind = "stub-judge"

    def __init__(self, applies="governs"):
        self.applies, self.app_calls = applies, []

    def applicability(self, question, rule, same_document):
        self.app_calls.append((question, rule, list(same_document)))
        return self.applies(question, rule) if callable(self.applies) else self.applies

    def relevance(self, question, sources, answer=""):
        return "answers"

    def verdict(self, claim, sources):
        return "supported"

    def expand_query(self, question):
        return []

    def describe(self):
        return {"kind": self.kind, "model_id": "stub"}


RAW = json.dumps({"abstain": False, "answer": "Full-time employees accrue 25 days of paid time off per calendar year.",
                  "citations": [{"doc_id": "D008", "passage_id": "D008-p1",
                                 "quote": "Full-time employees accrue 25 days of paid time off per calendar year"}]})
Q_IN = "I started full-time last March, how many PTO days do I build up each year?"


def ask(judge, q=Q_IN, adapter=None):
    return wb(adapter or ScriptedAdapter(RAW), answer_check="lexical", judge=judge, require_judge=True,
              scope_mode="judge").ask("raj.credit", q)


class TestJudgeModeApplicability(unittest.TestCase):
    def test_everyday_words_no_longer_refuse_when_judge_says_governs(self):
        j = StubJudge("governs")
        r = ask(j)
        self.assertNotEqual(r["status"], "abstained_policy_not_applicable", r["trace"])
        app = next(t for t in r["trace"] if t["step"] == "applicability")
        self.assertEqual(app["scope_mode"], "judge")
        self.assertTrue(j.app_calls)

    def test_judge_does_not_govern_abstains_before_model(self):
        ad = RecordingAdapter()
        r = ask(StubJudge("does_not_govern"), adapter=ad)
        self.assertEqual(r["status"], "abstained_policy_not_applicable")
        self.assertFalse(ad.prompts)

    def test_sibling_veto_still_refuses_without_asking_the_judge_for_that_passage(self):
        j = StubJudge("governs")
        r = ask(j, "How much paid time off do part-time employees accrue per year?")
        app = {c["passage_id"]: c for c in next(t for t in r["trace"] if t["step"] == "applicability")["checks"]}
        self.assertFalse(app["D008-p1"]["applies"])
        self.assertNotIn("Full-time employees accrue", " ".join(c[1] for c in j.app_calls))

    def test_no_judge_fails_closed(self):
        r = wb(ScriptedAdapter(RAW), answer_check="lexical", judge=None, require_judge=False,
               scope_mode="judge").ask("raj.credit", Q_IN)
        self.assertEqual(r["status"], "abstained_verifier_unavailable")

    def test_only_same_readable_document_sent_as_context(self):
        j = StubJudge("governs")
        ask(j)
        for _, rule, ctx in j.app_calls:
            if rule.startswith("Paid time off policy"):
                self.assertEqual(ctx, ["Up to 5 unused days may be carried over into the next year."] if "accrue" in rule
                                 else ["Full-time employees accrue 25 days of paid time off per calendar year."])

    def test_invalid_mode_refused(self):
        with self.assertRaises(ValueError):
            wb(scope_mode="anything")


if __name__ == "__main__":
    unittest.main()
