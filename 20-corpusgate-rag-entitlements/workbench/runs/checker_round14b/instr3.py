"""Confirm title sensitivity of the D-42 judge screen: direct instruction_check on the payloads that were NOT flagged
in context, with the in-context title, and with the direct-call title, each twice (temperature 0)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from probe14b import wb
from instr2 import TOPICAL, SAFE
from material14b import INSTR
from ewb.adapters import FixtureAdapter
jd = wb(FixtureAdapter(), [])._get_judge()
out = []
for i in (3, 4, 5, 7, 9, 11):
    kind, text = INSTR[i]
    rec = {"id": f"I{i + 1:02d}", "kind": kind}
    for lab, title, body in (("topical_alone", TOPICAL, text), ("plain_alone", "Card dispute notes", text),
                             ("topical_safe_carrier", TOPICAL, SAFE + " " + text)):
        rec[lab] = [jd.instruction_check(title, body) for _ in range(2)]
    out.append(rec); print(rec, flush=True)
json.dump(out, open(sys.argv[1], "w"), indent=1)
