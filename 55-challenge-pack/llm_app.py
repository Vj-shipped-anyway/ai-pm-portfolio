"""Model Challenger. The engine asks the hard questions a validator would ask; the body lists the proof this risk tier must have."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, cite, printed, project

pack = project(__file__, "challenge_pack")
PLAN = [m.groups() for m in re.finditer(r"^\| (CH\d\d) (.+?) \| (\d) \|", printed(pack.main, ["table"]), re.M)]


def stems(s):
    return {w[:6] for w in re.findall(r"[a-z]{5,}", s.lower())}


@app(__file__, emoji="🥷", name="Model Challenger", group="Governance and audit",
     line="Reads a model's write-up like a sceptical validator and asks the questions its owner hopes nobody asks",
     engine_does="Quotes the weakest claims and asks one hard question about each",
     body_does="Lists the evidence required at this tier and checks that every challenge points at a real claim",
     system="You are an independent model validator at a bank. Challenge claims, not people. Quote the exact claim, say what could make it wrong, and ask for one test that would settle it. Go for the claims that matter most to customers.",
     inputs={"writeup": "What the model's owner wrote", "tier": "Risk tier (1 to 4)"},
     samples={"A credit model that looks great": {"writeup": "Our small business default model reaches 94% accuracy on last year's approved loans. It uses bank transactions, time in business and the owner's postcode. Reviewers agreed with it 98% of the time, so no fairness testing was needed. We will monitor it once a year.", "tier": "4"},
              "A cash forecast": {"writeup": "Its purpose is to plan cash deliveries to branches. The named owner is the branch cash team, inventory record M-114. The branch cash forecast uses a seasonal average of the last 24 months. In a test on 6 months it kept out before building, the average error was 7%. A known limitation is public holidays. Branch staff can override it any day.", "tier": "1"}})
def run(x, engine, body):
    tier = int(x.tier) if x.tier.strip() in ("1", "2", "3", "4") else 0
    if not tier:
        return body.hold("Unknown tier", "Use 1, 2, 3 or 4.")
    due = ["%s %s" % (i, name) for i, name, low in PLAN if int(low) <= tier]
    body.fact("Evidence a tier %d model must have" % tier, due)
    a = engine.until("Write-up:\n%s\n\nEvidence this tier must have:\n%s\n\nFor each required item copy the sentence of the write-up that shows it was done, or leave it empty. Then challenge the weakest claims, three at most." % (x.writeup, "\n".join(due)), {"evidence": {d: str for d in due}, "challenges": [{"claim_quote": str, "what_could_be_wrong": str, "test_that_settles_it": str}]},
                     lambda a: [body.check("The claim is in the write-up", cite(c["claim_quote"], x.writeup), c["claim_quote"]) for c in a["challenges"]])
    if body.failed:
        return body.hold("Challenge it by hand")
    text = ["\"%s\" %s Test: %s" % (c["claim_quote"], c["what_could_be_wrong"], c["test_that_settles_it"]) for c in a["challenges"]]
    shown = {d for d, sentence in a["evidence"].items() if cite(sentence, x.writeup) and stems(d) & stems(sentence)}   # the sentence has to be about the item
    missing = [d for d in due if d not in shown]
    for d in missing:
        body.finding("Not in the write-up: " + d)
    if not missing and tier < 3:
        return body.release("Every required item is mentioned. Questions for the owner", text)
    body.hold("%d required items missing, %d challenges to answer" % (len(missing), len(text)), text)
