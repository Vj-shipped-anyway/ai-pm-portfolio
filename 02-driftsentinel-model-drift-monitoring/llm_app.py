"""Drift Diagnosis. The body finds which customers a model has started to see differently; the engine names the likely cause."""
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, load, rows, strays

LOGS = rows(load(__file__, "inference_logs.csv"))
FEATURES = {"dti": "debt to income", "fico": "credit score", "ltv": "loan to value"}
CHANGES = """2026-02-27: feature pipeline dti_v2025_11 deployed, debt to income now uses a new scaling step
2026-02-10: help text updated on the application form
2026-02-20: credit bureau feed moved to a new supplier, fico score format unchanged
2026-03-02: campaign for first-time buyers started, more applications with a high loan to value
2026-03-05: new dashboard for branch managers"""


def psi(before, after, bins=10):
    """Population stability index: 0.10 is worth a look, 0.25 is a real shift."""
    cuts = [sorted(before)[int(len(before) * i / bins)] for i in range(1, bins)]

    def share(xs):
        n = [0] * bins
        for v in xs:
            n[sum(v > c for c in cuts)] += 1
        return [max(k / len(xs), 0.001) for k in n]
    return sum((q - p) * math.log(q / p) for p, q in zip(share(before), share(after)))


@app(__file__, emoji="📉", name="Drift Diagnosis", group="Evals and releases",
     line="The overall numbers look fine, but one group of customers is being scored differently: finds it and why",
     engine_does="Reads the change log and picks the change that best explains the shift",
     body_does="Measures the shift feature by feature and group by group, then limits what may be done about it",
     system="You diagnose drift in a bank's credit model. Pick the one logged change whose date and subject fit the shift. If none fits, answer that no logged change explains it. Give one check that would prove you wrong. Never propose switching the model off by yourself.",
     inputs={"month": "Month to compare with January (2026-02 or 2026-03)", "changes": "Change log"},
     samples={"March, after a pipeline change": {"month": "2026-03", "changes": CHANGES}, "February, nothing special": {"month": "2026-02", "changes": CHANGES}})
def run(x, engine, body):
    mine = [r for r in LOGS if r["model_id"] == "credit_pd_v3"]
    old, new = [r for r in mine if r["date"].startswith("2026-01")], [r for r in mine if r["date"].startswith(x.month.strip())]
    if not new or not re.fullmatch(r"2026-(0[2-9]|1[0-2])", x.month.strip()):
        return body.hold("No data for that month", "Use 2026-02 or 2026-03.")
    groups = {"all customers": lambda r: True, "prime (720 and up)": lambda r: r["segment"].startswith("prime"), "subprime (650 to 680)": lambda r: r["segment"].startswith("subprime")}
    found = []
    for f, name in FEATURES.items():
        for g, inside in groups.items():
            a, b = ([float(r["feature_" + f]) for r in rs if inside(r) and r["feature_" + f]] for rs in (old, new))
            found.append((psi(a, b, 5), name, g, sum(a) / len(a), sum(b) / len(b)))
    lines = ["%s, %s: drift score %.2f, average %.3g to %.3g" % (n, g, s, p, q) for s, n, g, p, q in found]
    body.fact("January against %s (a drift score of 0.10 is worth a look, 0.25 is a real shift)" % x.month, lines)
    worst = max(found)
    if worst[0] < 0.25:
        return body.release("No real shift", "The largest is %.2f, in %s for %s." % worst[:3], proved="Code measured every feature, for all customers and for each group.")
    logged = [l.strip() for l in x.changes.splitlines() if l.strip()]
    options = tuple(dict.fromkeys(logged)) + ("none",)   # the entry itself, so the pick and the reason cannot point at different lines

    def test(a):
        text = a["why"] + a["check_that_would_prove_it_wrong"]
        body.check("Every figure was measured or logged", not strays(text, "\n".join(lines) + x.changes + "0.10 0.25"), ", ".join(strays(text, "\n".join(lines) + x.changes)))
        body.check("A logged change is named", a["cause"] != "none")
    a = engine.until("Largest shift: %s for %s.\nAll shifts:\n%s\n\nChange log:\n%s" % (worst[1], worst[2], "\n".join(lines), "\n".join(logged)),
                     {"cause": options, "why": str, "check_that_would_prove_it_wrong": str}, test)
    body.hold("%s has shifted for %s. The model owner decides" % (worst[1].capitalize(), worst[2]),
              ["Likely cause: " + (a["cause"] if a["cause"] != "none" else "no logged change explains it"), a["why"], "Check: " + a["check_that_would_prove_it_wrong"]] + body.failed)
