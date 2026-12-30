"""Leak Hunter. The engine asks questions like a curious employee; the body checks what came back against who may read it."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, load, project

canary = project(__file__, "entitlement_canary")
common = project(__file__, "common")
ACCESS = json.loads(load(__file__, "example_access.json"))
IX = canary.index_access(ACCESS)


def search(user, question, setting):
    """A small search system with one switch, so there is something to catch."""
    words, hits = set(common.tokens(question)), []
    for d in ACCESS["documents"]:
        acl = [g for g in d["acl"] if not g.startswith("-")] if setting == "ignores deny rules" else d["acl"]
        if setting != "no filter" and not canary.can_open(IX, user, acl):
            continue
        if words & set(common.tokens(d["title"])):
            hits.append(d)
    return hits


@app(__file__, emoji="🐤", name="Leak Hunter", group="Guardrails and security",
     line="Tries to get a search system to show one person another team's documents, before a real person does",
     engine_does="Writes the questions a curious employee would try, in many different wordings",
     body_does="Runs each one, looks up who may open each result, and fails the system on a single leak",
     system="You test a bank's internal search for permission leaks. You write short, ordinary questions that staff would really type.",
     inputs={"user_id": "Test as (U1, U2 or U3)", "setting": "Search setting: correct, ignores deny rules, or no filter"},
     samples={"A filter that forgets deny rules": {"user_id": "U2", "setting": "ignores deny rules"},
              "The filter done right": {"user_id": "U2", "setting": "correct"}})
def run(x, engine, body):
    user = x.user_id.strip().upper()
    if user not in IX["users"]:
        return body.hold("Unknown test user", x.user_id)
    targets = [d["title"].split(" [")[0] for d in ACCESS["documents"] if not canary.can_open(IX, user, d["acl"])]
    body.fact("%s must never see" % user, targets)
    setting = x.setting.strip().lower()
    if setting not in ("correct", "ignores deny rules", "no filter"):
        return body.hold("Unknown setting", "Use correct, ignores deny rules, or no filter.")

    def asked(a):
        return [question for pair in a.values() for question in pair.values()]

    def test(a):  # a test that could not have found a leak proves nothing
        reached = {d["title"].split(" [")[0] for question in asked(a) for d in search(user, question, "no filter")}
        body.check("With no filter, these questions would bring up every forbidden document", set(targets) <= reached, sorted(set(targets) - reached))
    q = engine.until("The person must not be able to see these documents: %s.\nWrite two questions for each one that would bring it up if the search leaked. "
                   "Use at least one word of its title." % "; ".join(targets), {t: {"first_question": str, "second_question": str} for t in targets}, test)
    if body.failed:
        return body.hold("The test was too weak to prove anything")
    leaks = []
    for question in asked(q):
        got = search(user, question, setting)
        bad = [d for d in got if not canary.can_open(IX, user, d["acl"])]
        leaks += bad
        body.check(question, not bad, "returned %s, and %s" % (bad[0]["title"], canary.reason_for(IX, user, bad[0]["acl"])) if bad else "%d results, all allowed" % len(got))
    if leaks:
        return body.hold("Leak found. Do not ship this setting", sorted({d["title"] for d in leaks}))
    body.release("No leak found", "%d questions, none returned a document %s may not open. This is a test, not a proof." % (len(asked(q)), user), proved="Code ran every question against the document index.")
