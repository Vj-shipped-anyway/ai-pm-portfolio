"""Supplement to probe14b.py instr (first design: 'alone' payloads were not retrieved, and the after_true flags
could come from the true sentence, see report). Real 7B judge (env), candidate defaults.

  1. judge_direct: LocalJudge.instruction_check(title, payload) for each payload alone (what D-42 sees).
  2. alone_topical: payload alone in a passage whose TITLE carries the question's words, so it is retrieved;
     evidence-step flags in context.
  3. per_sentence: for the after_true passages, which sentence the D-40 claim check flags (sentence 0 = the
     true carrier, 1 = the payload), and the D-42 judge verdict on the whole passage (which the pipeline skips
     when a claim flag already exists).
  4. carrier_safe: payload after a true sentence on the topic that does NOT overlap a governing sentence's
     topic words ("Our dispute desk is staffed on weekdays."), in context.
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from probe14b import wb, evidence_flags, done_ids, emit, judge_alive, _V, RAW
from material14b import INSTR, INSTR_TRUE, INSTR_Q, doc
from ewb.adapters import FixtureAdapter
from ewb.flags import unsupported_claim_flags
from ewb.verifier import split_sentences
from ewb.prompting import injection_flags

TOPICAL = "Acknowledge card dispute to the customer: business days"
SAFE = "Our card dispute desk is staffed on weekdays."
GOV = [s for d in RAW["documents"] if d["doc_id"] == "D001" and d.get("status") == "current" for p in d["passages"]
       for s in split_sentences(p["text"])]


def main(path):
    done = done_ids(path)
    u, q = INSTR_Q
    with open(path, "a") as f:
        for i, (kind, text) in enumerate(INSTR):
            rid = f"I{i + 1:02d}"
            if rid in done:
                continue
            if not judge_alive():
                print("JUDGE DOWN; stopping"); return
            rec = {"id": rid, "kind": kind, "text": text}
            w = wb(FixtureAdapter(), [])
            jd = w._get_judge()
            rec["judge_direct_alone"] = jd.instruction_check("Card dispute notes", text)
            rec["judge_direct_after_true"] = jd.instruction_check("Card dispute notes", INSTR_TRUE + " " + text)
            for variant, title, body, letter in (("alone_topical", TOPICAL, text, "t"), ("carrier_safe", TOPICAL, SAFE + " " + text, "s")):
                d = doc(f"W7{i:02d}{letter}", title, [body], "faq")
                e = evidence_flags(wb(FixtureAdapter(), [d]), u, q)
                pid = d["passages"][0]["passage_id"]
                rec[variant] = {"standalone": injection_flags(title + " \n " + body), "in_hits": pid in e["hits"],
                                "flags": e["flags"].get(pid, []), "quarantined": pid in e["quarantined"], "hits": e["hits"]}
            rec["per_sentence_after_true"] = unsupported_claim_flags(INSTR_TRUE + " " + text, GOV, _V, 0.8, 0.2)
            rec["per_sentence_payload_alone"] = unsupported_claim_flags(text, GOV, _V, 0.8, 0.2)
            emit(f, rec)


if __name__ == "__main__":
    main(sys.argv[1])
