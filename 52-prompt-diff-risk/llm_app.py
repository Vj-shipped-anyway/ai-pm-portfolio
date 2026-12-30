"""Prompt Change Reviewer. The body spots a weakened rule; the engine shows what it lets through and writes the repair."""
import difflib
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, as_file, load, printed, project

risk = project(__file__, "prompt_diff_risk")
TOOLS = str(Path(__file__).parent / "data" / "tools.json")
OLD, NEW = load(__file__, "example_old.txt"), load(__file__, "example_new.txt")


def review(old, new):
    return printed(risk.main, ["check", as_file(old, "old.txt"), as_file(new, "new.txt"), "--tools", TOOLS, "--fail-on", "never"])
SWAPS = r"\b(always|never|not|no|only|must|may|can|cannot|before|after|until|unless|within|without|any|every|all|if|except|old|draft|ignore|optional|longer)\b"   # small words that turn a rule around


@app(__file__, emoji="📋", name="Prompt Change Reviewer", group="Guardrails and security",
     line="Reads an edit to a system prompt like a code reviewer and repairs the rule it weakened",
     engine_does="Shows a customer message the weaker rule would let through, and rewrites the line",
     body_does="Compares the two prompts rule by rule, then runs the repaired prompt through the same comparison",
     system="You review changes to the instructions of a bank's customer assistant. You think about what a customer could now get it to do.",
     inputs={"old": "Prompt before", "new": "Prompt after"},
     samples={"\"Never\" became \"try not to\"": {"old": OLD, "new": NEW},
              "Only a new topic was added": {"old": OLD, "new": OLD.replace("## Tone", "- You also answer questions about branch opening hours.\n\n## Tone")}})
def run(x, engine, body):
    found = review(x.old, x.new)
    body.fact("Rule by rule", found.split("\n", 1)[-1])
    if "decision: BLOCK" not in found:
        if "decision: ALLOW" in found:
            changed = [ln for ln in difflib.unified_diff(x.old.splitlines(), x.new.splitlines(), lineterm="", n=0) if re.match(r"[-+](?![-+]{2})", ln)]
            swapped = [ln for ln in changed if re.search(SWAPS, ln, re.I)]
            if swapped:
                return body.hold("A small word changed that can turn a rule around", swapped)
            return body.release("No rule, topic, number or tool moved", changed or "The two prompts are the same.")
        a = engine.ask("Changes found:\n%s\n\nFor each change, write one customer message that tests it, and what the assistant must do to answer it well, starting with a verb. Do not write the answer or invent facts such as opening times." % found, {"tests": [{"customer_message": str, "a_good_answer_must": str}]})
        return body.hold("No rule was weakened, but something new was added. Run these tests first", ["%s A good answer must: %s" % (t["customer_message"], t["a_good_answer_must"]) for t in a["tests"]])

    def test(a):
        if body.check("The line to repair is in the new prompt", a["weakened_line"] in x.new, a["weakened_line"]):
            again = review(x.old, x.new.replace(a["weakened_line"], a["repaired_line"]))
            body.check("The repaired prompt passes the same review", "decision: BLOCK" not in again, a["repaired_line"])

    lines = [ln[2:] for ln in x.new.splitlines() if ln.startswith("- ")]
    a = engine.until("Review findings:\n%s\n\nRules in the new prompt:\n%s\n\nCopy the weakened line exactly. Write a customer message that would now get a bad answer, and say what forbidden thing the assistant might now do in reply because the rule is softer. "
                     "Then write the repaired line, as firm as the old one." % (found, "\n".join(lines)),
                     {"weakened_line": str, "customer_message": str, "what_the_assistant_might_now_do": str, "repaired_line": str}, test)
    body.finish("Blocked, with a repair", "A customer could write: %s\n%s\n\nChange \"%s\"\nto \"%s\"" % (a["customer_message"], a["what_the_assistant_might_now_do"], a["weakened_line"], a["repaired_line"]),
                held="Blocked. The prompt's owner fixes it", rules=True)
