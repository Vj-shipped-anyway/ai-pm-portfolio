"""Test every app without a language model. CI runs this on each change.

    python3 tools/check_apps.py         all apps
    python3 tools/check_apps.py 04 40   some apps
    python3 tools/check_apps.py --refresh
        write the body's steps of each recording again from the engine's saved answers, which stay as they are.
        For a change in the body that does not change what the engine is asked.

Two checks. No reply here is new model output.

1. Nonsense: every question gets a reply in the right shape with useless values. The body must reach a decision
   without crashing.
2. Replay: the answers saved in apps/runs/ are fed back in. Each recorded question must still be the question the
   app asks, and the body must reach the recorded decision. If an app changed, record it again.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from engine.body import discover, fingerprint  # noqa: E402
from engine.llm import to_schema  # noqa: E402


def nonsense(s):
    if "enum" in s:
        return s["enum"][0]
    if s["type"] == "object":
        return {k: nonsense(v) for k, v in s["properties"].items()}
    if s["type"] == "array":
        return [nonsense(s["items"])] * 2
    return {"string": "2026-01-10 nonsense", "integer": 1, "number": 1.0, "boolean": True}[s["type"]]


class Nonsense:
    def __init__(self):
        self.asked = 0

    def reply(self, system, messages, shape):
        self.asked += 1
        return nonsense(json.loads(json.dumps(to_schema(shape)))), 0


class Changed(Exception):
    pass


class Replay:
    def __init__(self, events):
        self.left = [e for e in events if e["by"] == "engine"]

    def reply(self, system, messages, shape):
        if not self.left or self.left[0]["key"] != fingerprint(system, messages):
            raise Changed("the app now asks something else")
        e = self.left.pop(0)
        return e["reply"], e["seconds"]


def check(a):
    problems, asked = [], 0
    if len(a.samples) < 2:
        problems.append("needs two samples")
    for label, values in a.samples.items():
        engine = Nonsense()
        try:
            a.start(values, engine, json.dumps)
        except Exception as e:  # any crash is a finding
            problems.append("%s: nonsense crashed it: %s: %s" % (label, type(e).__name__, e))
        asked += engine.asked
    if not asked:
        problems.append("never asks the engine")
    f = ROOT / "apps" / "runs" / (a.id + ".json")
    if not f.exists():
        return problems + ["no recorded run"]
    runs = {r["sample"]: r["events"] for r in json.loads(f.read_text(encoding="utf-8"))["runs"]}
    if set(runs) != set(a.samples):
        return problems + ["recorded samples differ from the app's samples"]
    for label, events in runs.items():
        try:
            end = a.start(a.samples[label], Replay(events), json.dumps)
            if end["kind"] != events[-1]["kind"] or end["label"] != events[-1]["label"]:
                problems.append("%s: replay ended in %s, the recording in %s" % (label, end["label"], events[-1]["label"]))
        except Changed as e:
            problems.append("%s: %s. Record it again" % (label, e))
        except Exception as e:
            problems.append("%s: replay crashed it: %s: %s" % (label, type(e).__name__, e))
    return problems


def refresh(a):
    f = ROOT / "apps" / "runs" / (a.id + ".json")
    rec = json.loads(f.read_text(encoding="utf-8"))
    for run in rec["runs"]:
        events = []
        a.start(a.samples[run["sample"]], Replay(run["events"]), events.append)
        run["events"] = events
    f.write_text(json.dumps(rec, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def main():
    apps = discover()
    if "--refresh" in sys.argv:
        for i in sorted(apps):
            try:
                refresh(apps[i])
            except Exception as e:
                print("%-6s not refreshed: %s" % (i, e))
        return 0
    ids = [i.upper() for i in sys.argv[1:]] or sorted(apps)
    bad = 0
    for i in ids:
        problems = check(apps[i])
        bad += bool(problems)
        for p in problems:
            print("%-6s %s: %s" % (i, apps[i].name, p))
    print("%d apps checked, %d with problems" % (len(ids), bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
