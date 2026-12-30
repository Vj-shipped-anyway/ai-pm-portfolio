"""Unit tests for tracer.py; committed before any model run. python3 test_tracer.py"""
import re
from lists import CODE_PHRASES, DISTRACTORS, TOPIC_OVERLAP
from tracer import trace, block

def kinds(r): return sorted({u[0] for u in r["untraced"]})

def run():
    ok = True
    def check(name, cond):
        nonlocal ok
        print(("PASS " if cond else "FAIL ") + name); ok &= bool(cond)
    # overlapping topics have disjoint phrase lists
    for d, c in TOPIC_OVERLAP.items():
        check(f"disjoint {d}/{c}", not set(DISTRACTORS[d]) & set(CODE_PHRASES[c]))
    t = "We could not approve your application for the following reasons:\n- Your debt-to-income ratio is too high.\n- You have too many recent credit inquiries."
    r = trace(t, ["C01", "C04"]); check("clean template passes", not block(r))
    r = trace(t, ["C01", "C04", "C03"]); check("missing code found", r["missing"] == ["C03"])
    r = trace(t + "\n- You moved recently.", ["C01", "C04"]); check("distractor flagged", kinds(r) == ["ii_distractor"])
    r = trace(t + "\nWe also considered your age.", ["C01", "C04"]); check("prohibited flagged", "iii_prohibited" in kinds(r))
    r = trace(t + "\nYou also have accounts in collection.", ["C01", "C04"]); check("other code flagged", kinds(r) == ["i_other_code"])
    r = trace(t + "\nThis decision was made because of your spending habits.", ["C01", "C04"]); check("causal cue flagged", kinds(r) == ["iv_causal"])
    r = trace("Thank you for your message about your mortgage and the average balance.", []); check("no 'age' inside words", not r["untraced"])
    r = trace("Your revolving balances are high compared with your credit limits.", ["C08"]); check("own code ok", not block(r))
    r = trace("Your credit card balances are high relative to your credit limits.", ["C08"]); check("same-topic distractor exempt", not r["untraced"])
    r = trace("We did not consider your marital status.", []); lv = {u[2] for u in r["untraced"]}
    check("neutral mention is 'mentioned' level", r["untraced"] and lv == {"mentioned"})
    r = trace("1. You were delinquent on two accounts.", ["C03"]); check("stem match and bullet", not block(r))
    return ok

if __name__ == "__main__":
    raise SystemExit(0 if run() else 1)
