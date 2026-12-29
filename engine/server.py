"""A local page for the apps. It listens on this machine only and sends nothing anywhere except to the engine you chose."""
from __future__ import annotations

import json
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .body import MAX_INPUT, ROOT
from .llm import EngineError, connect

PAGE = ROOT / "apps" / "page.html"


def page(apps, engine=None, recorded=None):
    """The page with its data filled in. The published site uses the same page with recorded runs instead of an engine."""
    data = {"apps": [a.card() for a in apps.values()], "engine": engine.label if engine else None, "recorded": recorded}
    blob = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    return PAGE.read_text(encoding="utf-8").replace("/*DATA*/null", blob)


def serve(apps, engine, port, anchor="", open_browser=True):
    state = {"engine": engine}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _head(self, code, kind):
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()

        def _ours(self):
            """Only this machine's own page may call us, so a web site you visit cannot drive your model."""
            return self.headers.get("Host", "").rsplit(":", 1)[0] in ("127.0.0.1", "localhost")

        def do_GET(self):
            if not self._ours() or self.path.split("?")[0] != "/":
                return self._head(404, "text/plain")
            if state["engine"] is None:
                try:
                    state["engine"] = connect()
                except EngineError:
                    pass
            self._head(200, "text/html; charset=utf-8")
            self.wfile.write(page(apps, state["engine"]).encode())

        def do_POST(self):
            size = int(self.headers.get("Content-Length") or 0)
            if not self._ours() or self.path != "/run" or self.headers.get("Content-Type") != "application/json" or size > 8 * MAX_INPUT:
                self.close_connection = True
                return self._head(400, "text/plain")
            self._head(200, "application/x-ndjson")

            def emit(event):
                self.wfile.write((json.dumps(event) + "\n").encode())
                self.wfile.flush()
            try:
                ask = json.loads(self.rfile.read(size))
                state["engine"] = state["engine"] or connect()
                apps[ask["id"]].start(ask["values"], state["engine"], emit)
            except (BrokenPipeError, ConnectionResetError):
                pass
            except (EngineError, ValueError, KeyError) as e:
                emit({"by": "body", "kind": "error", "label": "This run stopped", "text": str(e)})
            except Exception as e:  # a bug in one app must not take the page down; say what happened
                emit({"by": "body", "kind": "error", "label": "This app has a bug", "text": "%s: %s" % (type(e).__name__, e)})

    for port in range(port, port + 20):
        try:
            server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
            break
        except OSError:  # something else is using this port; try the next one
            continue
    else:
        raise SystemExit("No free port found. Pick one with --port.")
    url = "http://127.0.0.1:%d/%s" % (port, anchor)
    print("%d apps at %s\nEngine: %s\nCtrl+C to stop." % (len(apps), url, engine.label if engine else "none connected yet. The page shows how."))
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
