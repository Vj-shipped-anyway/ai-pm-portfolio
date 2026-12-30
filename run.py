#!/usr/bin/env python3
"""Open the apps. Standard library only, Python 3.9 or newer.

    python3 run.py                     every app, in your browser
    python3 run.py 51                  one app, in your browser
    python3 run.py 51 --cli            one app in the terminal, on its first sample
    python3 run.py 51 --cli --sample 2 another sample
    python3 run.py --list              what there is
    python3 run.py --doctor            which engine is connected
    python3 run.py 51 --record         run every sample on the connected engine and save the answers to apps/runs/

Choose the engine with --engine ollama|llamacpp|claude|openai|gemini and --model NAME.
Without them, the runner looks for a model already running on this machine.
"""
import argparse
import json
import sys
import time

from engine import EngineError, connect
from engine.body import ROOT, as_text, discover

INK = {"engine": "\033[38;5;208m", "body": "\033[36m", "bad": "\033[31m", "good": "\033[32m", "off": "\033[0m"}


def show(e):
    c = INK if sys.stdout.isatty() else dict.fromkeys(INK, "")
    if e["by"] == "engine":
        print("\n%sENGINE%s  (%.1f s)\n%s" % (c["engine"], c["off"], e["seconds"], as_text(e["reply"])))
    elif e["kind"] in ("release", "read", "hold"):
        print("\n%s%s%s  %s\n%s" % (c["good" if e["kind"] == "release" else "bad"], e["kind"].upper(), c["off"], e["label"], e["text"]))
        if e.get("own"):
            print("\n%sIn the engine's own words, so read before use:%s\n%s" % (c["engine"], c["off"], "\n".join("  " + s for s in e["own"])))
    else:
        mark = {True: "pass", False: "STOP", None: "NOTE" if e["kind"] == "finding" else "    "}[e.get("ok")]
        print("%sbody%s  %s  %s%s" % (c["body"], c["off"], mark, e["label"], "\n" + e["text"] if e["text"] else ""))


def record(a, engine):
    out = {"id": a.id, "engine": engine.model, "provider": engine.provider, "date": time.strftime("%Y-%m-%d"), "runs": []}
    for label, values in a.samples.items():
        events, start = [], time.time()
        a.start(values, engine, events.append)
        out["runs"].append({"sample": label, "events": events})
        print("%-6s %-34s %-44s %-8s %4.0f s" % (a.id, a.name, label[:44], events[-1]["kind"], time.time() - start), flush=True)
    path = ROOT / "apps" / "runs" / (a.id + ".json")
    path.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("ids", nargs="*")
    p.add_argument("--engine", choices=("ollama", "llamacpp", "claude", "openai", "gemini"))
    p.add_argument("--model")
    p.add_argument("--sample", type=int, default=1)
    p.add_argument("--port", type=int, default=8321)
    for flag in ("--cli", "--list", "--doctor", "--record", "--no-browser"):
        p.add_argument(flag, action="store_true")
    o = p.parse_args()
    for stream in (sys.stdout, sys.stderr):  # Windows consoles default to an encoding without emoji
        stream.reconfigure(encoding="utf-8", errors="replace")
    apps = discover()
    unknown = [i for i in o.ids if i.upper() not in apps]
    if unknown:
        p.error("no app with id %s. See: python3 run.py --list" % ", ".join(unknown))
    chosen = [apps[i.upper()] for i in o.ids] or list(apps.values())

    if o.list:
        for a in chosen:
            print("%-6s %s %-34s %s" % (a.id, a.emoji, a.name, a.line))
        return 0
    try:
        engine = connect(o.engine, o.model)
    except EngineError as e:
        if o.cli or o.record or o.doctor or o.engine:
            print(e, file=sys.stderr)
            return 2
        engine = None
    if o.doctor:
        print("Engine connected: %s" % engine.label)
        return 0
    try:
        if o.record:
            for a in chosen:
                record(a, engine)
            return 0
        if o.cli:
            a = chosen[0]
            if not 1 <= o.sample <= len(a.samples):
                p.error("app %s has samples 1 to %d" % (a.id, len(a.samples)))
            label = list(a.samples)[o.sample - 1]
            print("%s %s, on the sample \"%s\"\nEngine: %s\n" % (a.emoji, a.name, label, engine.label))
            a.start(a.samples[label], engine, show)
            return 0
    except ValueError as e:
        print("\nThis run stopped: %s" % e, file=sys.stderr)
        return 2
    except EngineError as e:
        print("\nThe engine stopped: %s" % e, file=sys.stderr)
        return 2
    from engine.server import serve
    serve(apps, engine, o.port, "" if not o.ids else "#" + chosen[0].id, open_browser=not o.no_browser)
    return 0


if __name__ == "__main__":
    sys.exit(main())
