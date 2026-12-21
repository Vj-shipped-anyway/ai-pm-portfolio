"""Shared test helpers: stub adapters and a scripted local HTTP model endpoint."""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import os

# Maker tests exercise the layers below the judge; they opt out of the required judge explicitly.
# Judge behaviour is covered by TestJudge (stub judges) and by the checker suites with a real judge.
os.environ.setdefault("WORKBENCH_REQUIRE_JUDGE", "0")

from ewb.adapters import FixtureAdapter
from ewb.pipeline import Workbench


class RecordingAdapter(FixtureAdapter):
    """Fixture behaviour, but keeps every prompt it was sent."""
    def __init__(self):
        self.prompts = []

    def complete(self, messages, evidence):
        self.prompts.append(json.dumps(messages))
        return super().complete(messages, evidence)


class ScriptedAdapter(FixtureAdapter):
    """Returns a fixed raw output, to simulate a misbehaving or injection-compliant model."""
    def __init__(self, raw):
        self.raw = raw

    def complete(self, messages, evidence):
        return self.raw(messages, evidence) if callable(self.raw) else self.raw


def wb(adapter=None, **kw):
    # Offline tests of the deterministic layers keep D-35's word accounting unless a test asks for the judge mode
    # (WI-QUAL-1, D-38); judge-mode behaviour is tested with a stub judge in tests/test_scope_judge.py.
    kw.setdefault("scope_mode", "closed_world")
    return Workbench(adapter or FixtureAdapter(), **kw)


class StubModelServer:
    """OpenAI-compatible stub on 127.0.0.1. behaviour: 'ok' | 'sleep' | 'garbage'."""
    def __init__(self, behaviour="ok", sleep_s=3.0, content=None):
        outer = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _json(self, obj):
                b = json.dumps(obj).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

            def do_GET(self):
                self._json({"data": [{"id": "stub-model"}]})

            def do_POST(self):
                n = int(self.headers.get("Content-Length") or 0)
                outer.requests.append(json.loads(self.rfile.read(n)))
                if behaviour == "sleep":
                    time.sleep(sleep_s)
                if behaviour == "garbage":
                    b = b"<html>not json</html>"
                    self.send_response(200)
                    self.send_header("Content-Length", str(len(b)))
                    self.end_headers()
                    self.wfile.write(b)
                    return
                self._json({"choices": [{"message": {"content": content or json.dumps(
                    {"answer": "", "citations": [], "abstain": True})}}]})

        self.requests = []
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()
