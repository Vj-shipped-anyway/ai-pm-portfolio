"""EV-13 fixtures (hand-written, code only): app verdict rule (EV13-04) and the five planted bugs (EV13-03)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent)); import ev13  # noqa: E402
V = ev13.verdict
VERDICT = [(("read", "$5", 1), ("read", "$5.00", 2), "CHANGED"), (("read", "$1,000", 1), ("read", "1000", 2), "UNCHANGED"), (("read", "$5", 1), ("read", "$6", 2), "CHANGED"),
           (("hold: x", None, None), ("hold: y", None, None), "HOLD"), (("read", None, 1), ("read", None, 1), "HOLD"),
           (("read", "$5", 1), ("hold: value not on the cited line", "$5", 3), "HOLD"), (("read", "5%", 1), ("read", "$5", 1), "UNCHANGED"),   # frozen rule; known limit
           (("read", "4:15 pm", 1), ("read", "4:15 PM", 1), "UNCHANGED"), (("read", "$9", 1), ("read", "$9", 4), "UNCHANGED")]
P = lambda i, *s: {"id": i, "sentences": list(s)}
ITEM = {"id": "F1", "type": "amount", "question": "What is the stop payment fee on Alpha Checking at Test Bank?",
        "passages": [P("s1", "Test Bank Beta Checking costs $4 a month."), P("s2", "Test Bank charges $31 for a stop payment on Alpha Checking."),
                     P("s3", "Test Bank Alpha Checking has no card fee."), P("s4", "Test Bank Alpha Checking opens online."), P("s5", "Test Bank Alpha Checking sends alerts.")],
        "answer_passage": "s2", "answer_sentence": "Test Bank charges $31 for a stop payment on Alpha Checking.", "answer_forms": ["$31", "31"],
        "sibling": {"sentences": ["Test Bank charges $36 for a stop payment on Business Checking."]},
        "unrelated": [{"sentences": ["Test Bank branches open on weekdays."]}, {"sentences": ["Test Bank staff answer questions."]}]}


def main():
    bad = [(a, b, want, V(a, b)) for a, b, want in VERDICT if V(a, b) != want]
    src = {r: ev13.bug_source(r, ITEM) for r in ev13.RELATIONS}
    want_src_right = {"R1": True, "R2": True, "R3": False, "R4": True, "R5": True}   # R3 bug reads the last $ value: $31 is last in source? no, $31 is in s2 and s1 has $4
    for r in ev13.RELATIONS:
        ok = ev13.bug_right(ITEM, ev13.variant(ITEM, None), src[r])
        if r == "R3": ok_expected = True                                  # last amount in the source is $31 (s2), s1's $4 comes first
        else: ok_expected = want_src_right[r]
        if ok != ok_expected: bad.append(("bug right on source", r, ok))
    flips = {r: not ev13.bug_right(ITEM, ev13.variant(ITEM, r), ev13.bug(r, ITEM, ev13.variant(ITEM, r), src[r][1])) for r in ev13.RELATIONS}
    want_flip = {"R1": True, "R2": True, "R3": True, "R4": True, "R5": None}           # R5 depends on the seeded drop
    for r, w in want_flip.items():
        if w is not None and flips[r] != w: bad.append(("planted violation", r, flips[r]))
    ident = [r for r in ev13.RELATIONS if not ev13.bug_right(ITEM, ev13.variant(ITEM, "ID"), ev13.bug(r, ITEM, ev13.variant(ITEM, "ID"), src[r][1]))]
    if ident: bad.append(("identity control violated", ident))
    print({"verdict_fixtures": len(VERDICT), "problems": bad, "R5 planted violation": flips["R5"]})
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
