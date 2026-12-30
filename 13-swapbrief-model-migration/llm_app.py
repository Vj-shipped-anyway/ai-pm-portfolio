"""Model Swap Brief. The body tests the new model against the old one, slice by slice; the engine writes the one-page decision."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import about, app, project, strays

brief = project(__file__, "step_04_with_swapbrief")
DEMO = {}


def result(prompt):
    if prompt not in DEMO:
        DEMO[prompt] = brief.analyze(brief.load_dataset(), prompt, 300, 13)
    return DEMO[prompt]


@app(__file__, emoji="🔁", name="Model Swap Brief", group="Evals and releases",
     line="Should you move to the vendor's new model? Reads 600 simulated test answers and writes the decision on one page",
     engine_does="Explains the decision to a sponsor who has two minutes",
     body_does="Makes the decision from paired tests on each topic, cost and speed, then checks the page against it",
     system="You write one-page decision briefs for a bank sponsor. Use only the numbers given, exactly as written. Say the decision first, then the worst news, then what to watch. No jargon.",
     inputs={"prompt": "Prompt used with the new model (old or retuned)"},
     samples={"Keep the old prompt": {"prompt": "old"}, "Retune the prompt first": {"prompt": "retuned"}})
def run(x, engine, body):
    r = result("B_new_prompt" if x.prompt.strip().lower().startswith("re") else "B_old_prompt")
    facts = ["%s (%s): %.1f%% to %.1f%%, %s" % (s["slice"], s["severity"], s["acc_a"] * 100, s["acc_b"] * 100, s["status"]) for s in r["slices"]]
    body.fact("Decision by rule: " + r["decision"], r["reasons"])
    body.fact("Accuracy by topic, old model to new", facts)
    known = "\n".join(["Decision: " + r["decision"]] + r["reasons"] + facts)
    options = ("GO", "GO WITH GUARDRAILS", "NO-GO")

    def test(a):
        body.check("It reports the decision the tests made", a["decision"] == r["decision"], a["decision"])
        body.check("The brief is about these tests", about(a["brief"], known), a["brief"])
        body.check("Every figure is from the tests", not strays(a["brief"] + " " + a["watch_first"], known), ", ".join(strays(a["brief"] + " " + a["watch_first"], known)))
    a = engine.until("Simulated test results for a model change.\n" + known, {"decision": options, "brief": str, "watch_first": str}, test)
    body.finish(a["decision"], [a["brief"], "Watch first: " + a["watch_first"]], held="Do not send this brief")
