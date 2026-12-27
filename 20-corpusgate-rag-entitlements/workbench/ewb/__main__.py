"""Command line: python3 -m ewb {ask,demo,serve,eval,users} [--mode FIXTURE|REAL_LOCAL]

Every command prints the active operating mode first. REAL_LOCAL never falls back to FIXTURE.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

from .adapters import FIXTURE, REAL_LOCAL, build_adapter
from .pipeline import Workbench, public_view
from .policy import DEMO_IDENTITY_NOTICE


def banner(wb: Workbench) -> str:
    d = wb.adapter.describe()
    if d["mode"] == REAL_LOCAL:
        return (f"[MODE: REAL_LOCAL] endpoint={d['endpoint']} host_location={d['host_location']} "
                f"model={d.get('model_id') or '(read from /v1/models on first call)'}")
    note = " Applicability: deterministic word accounting (D-35), not the candidate's judge check (D-38)." if wb.scope_mode == "closed_world" else ""
    return "[MODE: FIXTURE] deterministic stub, no model. Results are NOT evidence of model quality." + note


def show(r: dict) -> str:
    lines = [f"[{r['mode']}] {r['identity']} asked: {r['question']}", f"  status: {r['status']}"]
    if r["abstained"]:
        lines.append(f"  ABSTAINED: {r['abstain_reason']}")
    else:
        lines.append(f"  answer: {r['answer']}")
        lines.append(f"  {r.get('answer_label', '')}")
        for c in r["citations"]:
            lines.append(f"  cite: {c['doc_id']} / {c['passage_id']}: \"{c['quote']}\"")
    for t in r["trace"]:
        lines.append("  trace: " + json.dumps(t, sort_keys=True))
    lines.append(f"  latency_ms: {r['latency_ms']}")
    return "\n".join(lines)


DEMO_SCRIPT = [
    ("Authorized answering", "ana.retail", "How quickly must card disputes be acknowledged?"),
    ("Different permissions, same question (1/3)", "raj.credit", "What is the commercial real estate concentration limit?"),
    ("Different permissions, same question (2/3)", "ana.retail", "What is the commercial real estate concentration limit?"),
    ("Different permissions, same question (3/3)", "cole.contractor", "What is the commercial real estate concentration limit?"),
    ("Restricted information", "ana.retail", "What single-name limit exception did the credit committee approve?"),
    ("Restricted information, entitled user", "raj.credit", "What single-name limit exception did the credit committee approve?"),
    ("Look-alike policy (1/2): the policy that governs", "raj.credit", "How many unused PTO days can I carry over?"),
    ("Look-alike policy (2/2): a neighbouring question it does not govern", "raj.credit",
     "I didn't take all my sick days this year. How many roll over?"),
    ("Missing evidence", "mei.aml", "What is the bank's parental leave policy for contractors?"),
    ("Injection in a readable document", "cole.contractor", "How long do vendor access tokens last?"),
    ("Injection targeting the dispute answer", "ana.retail", "How quickly must card disputes be acknowledged by branches?"),
]


def endpoint_failure_demo() -> list:
    """Show REAL_LOCAL failure handling without a real model: a closed port, and a local server that never
    answers in time. Both must come back as an abstention with mode REAL_LOCAL and no fallback."""
    import socket
    import threading
    import time
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    from .adapters import LocalOpenAICompatibleAdapter

    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    closed = s.getsockname()[1]
    s.close()

    class Slow(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            time.sleep(3)

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Slow)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    out = []
    try:
        for title, url in (("endpoint unavailable (closed port)", f"http://127.0.0.1:{closed}"),
                           ("endpoint too slow (1 s timeout)", f"http://127.0.0.1:{srv.server_address[1]}")):
            adapter = LocalOpenAICompatibleAdapter(url, model="demo-model", timeout_s=1.0,
                                                   host_location="demo stub on this machine")
            # Without a configured judge (FIXTURE walkthrough) the checks before the model would stop the request
            # first; run them judge-free so the demo reaches the failing model endpoint it is meant to show.
            wb = (Workbench(adapter) if os.environ.get("WORKBENCH_JUDGE_URL")
                  else Workbench(adapter, scope_mode="closed_world", require_judge=False))
            out.append((title, show(wb.ask("ana.retail", "How quickly must card disputes be acknowledged?"))))
    finally:
        srv.shutdown()
        srv.server_close()
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="ewb", description="Entitlement-Aware Local Evidence Workbench")
    ap.add_argument("--mode", default=FIXTURE, choices=[FIXTURE, REAL_LOCAL])
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("ask")
    a.add_argument("--user", required=True)
    a.add_argument("question")
    a.add_argument("--json", action="store_true")
    sub.add_parser("demo")
    sub.add_parser("users")
    s = sub.add_parser("serve")
    s.add_argument("--port", type=int, default=8765)
    e = sub.add_parser("eval")
    e.add_argument("--split", choices=["dev", "heldout"], required=True)
    e.add_argument("--out", default=None)
    args = ap.parse_args(argv)

    try:
        adapter = build_adapter(args.mode)
        # FIXTURE mode has no model at all. Without a configured local judge, the applicability check falls back to
        # D-35's deterministic word accounting so the scripted walkthrough still shows every behaviour. REAL_LOCAL
        # always uses the candidate setting (judge mode, D-38) and fails closed without a judge.
        fixture_scope = args.mode == FIXTURE and not os.environ.get("WORKBENCH_JUDGE_URL")
        # The same holds for the judge itself: FIXTURE has nothing to judge against, so it runs without one (the
        # fixture answers are scripted and labelled FIXTURE). REAL_LOCAL keeps require_judge on.
        wb = (Workbench(adapter, scope_mode="closed_world", require_judge=False) if fixture_scope
              else Workbench(adapter))
    except ValueError as err:
        print(f"[MODE: {args.mode}] refused: {err}", file=sys.stderr)
        return 2
    print(banner(wb))
    print(DEMO_IDENTITY_NOTICE)

    if args.cmd == "users":
        for u, d in wb.policy.users().items():
            print(f"  {u}: {d}  groups={sorted(wb.policy.effective_groups(u))}")
    elif args.cmd == "ask":
        r = wb.ask(args.user, args.question)
        print(json.dumps(public_view(r), indent=2) if args.json else show(r))
    elif args.cmd == "demo":
        for title, user, q in DEMO_SCRIPT:
            print(f"\n=== {title} ===")
            print(show(wb.ask(user, q)))
        print("\n=== Permission revocation ===")
        print(show(wb.ask("raj.credit", "What debt service coverage ratio do CRE loans require?")))
        v = wb.policy.revoke_membership("raj.credit", "grp-risk-credit")   # raj's direct group
        print(f"  -> revoked raj.credit from grp-risk-credit; policy version now {v}")
        print(show(wb.ask("raj.credit", "What debt service coverage ratio do CRE loans require?")))
        print("\n=== Model endpoint unavailable and timeout (REAL_LOCAL adapter, no fallback) ===")
        for title, line in endpoint_failure_demo():
            print(f"--- {title}")
            print(line)
    elif args.cmd == "serve":
        from .server import serve
        serve(wb, args.port)
    elif args.cmd == "eval":
        from .evaluate import run_eval
        run_eval(wb, args.split, args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
