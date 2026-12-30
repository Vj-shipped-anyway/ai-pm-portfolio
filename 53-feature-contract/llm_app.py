"""Data Contract Writer. The engine turns a data team's notes into rules; the body tests today's file against them."""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, as_file, load, printed, project

contract = project(__file__, "feature_contract")
BAD = "\n".join(load(__file__, "example_batch.csv").splitlines()[:9]) + "\n"
GOOD = "\n".join([BAD.splitlines()[0]] + [",".join([c if i != 1 else "%.4f" % (float(c) / 100) for i, c in enumerate(l.split(","))]) for l in BAD.splitlines()[1:]]) + "\n"
NOTES = "dti_ratio is monthly debt over monthly income as a ratio, so never above 1.5. fico_score is 300 to 850. ltv_ratio is loan over collateral, 0 to 1.5. annual_income_usd is dollars a year, up to 5 million. employment_status is employed, self_employed, retired, student or unemployed. months_on_book is 0 to 600."
FIELD = {"name": str, "type": ("string", "integer", "number"), "has_range": bool, "min": float, "max": float, "allowed_values": [str]}


@app(__file__, emoji="🤝", name="Data Contract Writer", group="Evals and releases",
     line="Turns notes about a data feed into checks, and catches the day someone sends percent instead of a ratio",
     engine_does="Writes one rule for each column from the notes",
     body_does="Loads the rules, runs them on today's file and names the first bad value",
     system="You write data contracts from notes. One field per column, in the file's order. Use the ranges and allowed values in the notes, nothing else. has_range is false when the notes give no range; then use 0 for min and max. Leave allowed_values empty unless the notes list them.",
     inputs={"notes": "Notes about the columns", "batch": "Today's file (CSV)"},
     samples={"Percent sent instead of a ratio": {"notes": NOTES, "batch": BAD}, "A good day": {"notes": NOTES, "batch": GOOD}})
def run(x, engine, body):
    columns = x.batch.splitlines()[0].split(",")

    def build(a):
        out = []
        for f in a["fields"]:
            d = {"name": f["name"], "type": f["type"]}
            if f["has_range"] and f["type"] != "string":
                d.update(min=f["min"], max=f["max"])
            if f["allowed_values"] and f["type"] == "string":
                d["allowed"] = f["allowed_values"]
            out.append(d)
        return {"contract": "drafted", "version": "1.0.0", "unexpected_columns": "warn", "max_bad_rate": 0.02, "fields": out}

    def test(a):
        body.check("One rule for each column", [f["name"] for f in a["fields"]] == columns, ", ".join(f["name"] for f in a["fields"]))
        for f in a["fields"]:
            for end in ("min", "max"):
                n = "%g" % f[end]
                if f["has_range"] and f[end]:
                    body.check("%s %s comes from the notes" % (f["name"], end), n in x.notes.replace(",", "") or (f[end] >= 1e6 and "%g million" % (f[end] / 1e6) in x.notes), "{:,}".format(f[end]))
            if f["type"] != "string" and f["has_range"] and re.search(r"ratio|_pct|rate$", f["name"]) and f["max"] > 100:
                body.check("%s has a sane upper limit" % f["name"], False, "%g is far too high for a ratio" % f["max"])
        used = {"%g" % f[e] for f in a["fields"] if f["has_range"] for e in ("min", "max")} | {"%g" % (f["max"] / 1e6) for f in a["fields"] if f["has_range"]}
        lost = [n for n in re.findall(r"\d+(?:\.\d+)?", x.notes.replace(",", "")) if "%g" % float(n) not in used]
        body.check("Every limit in the notes became a rule", not lost, "not used: " + ", ".join(lost) if lost else "")
        words = [f["name"] for f, v in zip(a["fields"], x.batch.splitlines()[1].split(",")) if f["type"] == "string" and re.fullmatch(r"-?\d+(\.\d+)?", v)]
        body.check("Number columns are typed as numbers", not words, ", ".join(words))
    a = engine.until("Notes:\n%s\n\nColumns: %s\nFirst row: %s" % (x.notes, ", ".join(columns), x.batch.splitlines()[1]), {"fields": [FIELD]}, test)
    if body.failed:
        return body.hold("Fix the rules first")
    rules = build(a)
    body.fact("The contract", ["%s: %s%s" % (f["name"], f["type"], ", %g to %g" % (f["min"], f["max"]) if "min" in f else ", one of " + ", ".join(f["allowed"]) if "allowed" in f else "") for f in rules["fields"]])
    report = printed(contract.main, ["check", as_file(json.dumps(rules), "contract.json"), as_file(x.batch, "batch.csv"), "--fail-on", "never"])
    body.check("Today's file keeps the contract", "decision: PASS" in report, report)
    body.finish("Load the file", report, held="Stop the load")
