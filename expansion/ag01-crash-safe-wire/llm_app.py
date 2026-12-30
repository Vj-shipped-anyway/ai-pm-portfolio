"""Crash Restart Check. The engine reads a crash alert from a payment worker; the body kills a real worker at that point, restarts it, and counts the money."""
import os
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, cite, project
from steps import against, effect_said  # noqa: E402

wr = project(__file__, "wire_run")
NAMES = [s for s, _ in wr.STEPS]
NOUNS = {"hold": ["funds", "money", "hold"], "debit": ["debit", "money", "funds"], "wire": ["wire", "wires", "payment"], "fee": ["fee", "wire fee"], "notify": ["text", "message", "notice", "customer text"]}  # the only nouns a plain shape may use
WORDS = {"hold": ("hold", "reserv"), "debit": ("debit", "balance"), "wire": ("wire", "network"), "fee": ("fee\\b",), "notify": ("notif", "text\\b", "sms", "message")}


def replay(mode, kill):
    """Kill a real worker process at the alert's point, restart it once, and count each effect in the outside world."""
    with tempfile.TemporaryDirectory() as d:
        wr.new_workspace(d)
        first = wr.run_in_child(wr.worker, mode, d, "R1", kill)
        second = wr.run_in_child(wr.worker, mode, d, "R1", None)
        world = wr.World(os.path.join(d, "world.db"))
        return first, second, {s: world.count("R1", s) for s in NAMES}


DONE = r"(?:acknowledged|sent|delivered|posted|reserved|debited|taken|charged|wired|texted|completed|done|went out)"
NOT_DONE = {"hold": "(?:reserved|placed)", "debit": "(?:debited|taken)", "wire": "sent", "fee": "charged", "notify": "sent"}  # "had not" only with the verb that is the effect itself
NOT_YET = r"n't\b|\b(no|not|nothing|never|yet|before|while preparing|about to|failed to|could not)\b"


@app(__file__, emoji="💥", name="Crash Restart Check", group="Agents and tools",
     line="Reads the alert from a payment worker that died mid-wire and replays that crash on a reference worker, to show whether a plain restart would pay twice",
     engine_does="Works out from the alert which of the five steps was running and whether its effect had happened yet",
     body_does="Accepts 'had not happened' only in one exact shape ('No funds had been reserved yet.'), 'had happened' only as a whole sentence with no modal word, and every other sentence only as the crash itself ('...was OOM-killed while preparing the hold.') or another exact 'had not'; anything else goes to a person; then kills the project's reference worker at that point, restarts it, and counts every effect",
     system="You read alerts from a bank's payment worker. Its steps, in order: hold (reserve the money), debit (take it from the balance), wire (send it on the "
            "payment network), fee (charge the wire fee), notify (text the customer). Say which step was running and whether its effect had already happened.",
     inputs={"alert": "The crash alert or incident note"},
     samples={"Died before reserving": {"alert": "payments-worker-3 was OOM-killed at 14:02:11 while preparing the $15,000 hold. No funds had been reserved yet."},
              "Died after the network took the wire": {"alert": "Host reboot at 09:41. The payment network acknowledged wire R1 for $15,000, then the worker died before it could record the send."}})
def run(x, engine, body):
    def test(a):
        q = a["quote"].lower()
        body.check("The quote is in the alert", cite(a["quote"], x.alert), a["quote"])
        body.check("The quote is about the %s step" % a["step"], any(re.search(r"\b" + w, q) for w in WORDS[a["step"]]), a["quote"])
        said = effect_said(a["quote"], WORDS[a["step"]], a["effect_already_happened"], DONE if a["effect_already_happened"] else NOT_DONE[a["step"]], NOT_YET, NOUNS[a["step"]], x.alert)
        body.check("The quote says the effect %s happened" % ("had" if a["effect_already_happened"] else "had not"), said, a["quote"])
    a = engine.until("Alert:\n%s\n\nWhich step was running, did its effect already happen, and which words say so?" % x.alert,
                     {"step": tuple(NAMES), "effect_already_happened": bool, "quote": str}, test)
    late = against(x.alert, a["quote"], a["step"], a["effect_already_happened"], NAMES, WORDS, DONE, NOUNS, NOT_DONE)
    body.check("No other sentence says otherwise, or reports a later step done", not late, " ".join(late))
    if body.failed:
        return body.hold("A person reads the alert", body.failed)
    kill = (NAMES.index(a["step"]), "after_effect" if a["effect_already_happened"] else "before_effect")
    counts = {}
    for mode, label in (("baseline", "Restart from the top, idempotency keys only"), ("journal", "Restart with a journal that looks the payment up first")):
        first, second, counts[mode] = replay(mode, kill)
        body.fact("Reference worker, %s: first run %s, restart exit %s" % (label, first, second), {s: "%d time%s" % (c, "" if c == 1 else "s") for s, c in counts[mode].items()})
    twice = [s for s, c in counts["baseline"].items() if c > 1]
    point = "a crash %s the %s step" % (kill[1].replace("_effect", ""), a["step"])
    if twice:
        return body.release("A plain restart would repeat: %s" % ", ".join(twice),
                            "On the reference worker, %s makes a restart from the top do %s twice. Restart only with a journal that asks the payment network first." % (point, " and ".join(twice)))
    if a["effect_already_happened"]:
        return body.hold("A person checks the effect before a restart", "the alert says the %s had already happened; the reference worker repeats nothing, but a person confirms it on the real system first" % a["step"])
    body.release("A plain restart is safe at this point", "On the reference worker, %s is repaired by a restart from the top: every step happened once." % point)
