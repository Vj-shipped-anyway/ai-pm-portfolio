"""Minimal demo UI on the standard library HTTP server. Binds to 127.0.0.1 only.

Every page shows the DEMO IDENTITY notice and the active operating mode. All dynamic text is
HTML-escaped. The revoke button exists to demonstrate revocation; it is a demo control, not an
administration interface, and has no authentication.
"""

from __future__ import annotations

import html
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

from .pipeline import Workbench, public_view
from .policy import DEMO_IDENTITY_NOTICE, UnknownIdentity

CSS = """
body{font:15px/1.5 system-ui,-apple-system,Segoe UI,sans-serif;max-width:920px;margin:2rem auto;padding:0 1rem;color:#1b1f24}
h1{font-size:1.35rem;margin:0 0 .25rem} .mode{display:inline-block;padding:.2rem .6rem;border-radius:4px;font-weight:600}
.FIXTURE{background:#fff4d6;border:1px solid #c99a00} .REAL_LOCAL{background:#dff5e3;border:1px solid #2e7d32}
.notice{font-size:.85rem;color:#5b616b;margin:.5rem 0 1rem} form{display:grid;gap:.5rem;margin:1rem 0}
label{font-weight:600} select,input,button{font:inherit;padding:.45rem} button{cursor:pointer}
.card{border:1px solid #d0d7de;border-radius:6px;padding:1rem;margin:1rem 0} .abst{border-color:#b35900}
blockquote{margin:.3rem 0;padding-left:.75rem;border-left:3px solid #8c959f;color:#3d444d}
pre{background:#f6f8fa;padding:.75rem;overflow:auto;font-size:.8rem} :focus-visible{outline:3px solid #0969da;outline-offset:2px}
"""


def esc(x) -> str:
    return html.escape(str(x), quote=True)


def page(wb: Workbench, result: dict | None = None, user: str = "", question: str = "", note: str = "") -> str:
    d = wb.adapter.describe()
    mode_txt = d["mode"] + (f" · {d.get('model_id') or 'model id on first call'} @ {d.get('endpoint_host')} "
                            f"({d.get('host_location')})" if d["mode"] == "REAL_LOCAL" else " · deterministic stub, no model")
    opts = "".join(f'<option value="{esc(u)}"{" selected" if u == user else ""}>{esc(n)}</option>'
                   for u, n in wb.policy.users().items())
    out = [f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
           f"<title>Evidence Workbench</title><style>{CSS}</style></head><body><main>",
           "<h1>Entitlement-Aware Local Evidence Workbench</h1>",
           f"<p><span class='mode {esc(d['mode'])}' data-testid='mode'>MODE: {esc(mode_txt)}</span></p>",
           f"<p class='notice' data-testid='identity-notice'>{esc(DEMO_IDENTITY_NOTICE)} Policy version {wb.policy.version}.</p>",
           "<form method='post' action='/ask'>",
           f"<label for='user'>Demo identity</label><select id='user' name='user'>{opts}</select>",
           f"<label for='q'>Question</label><input id='q' name='question' value='{esc(question)}' required>",
           "<button type='submit'>Ask</button></form>",
           "<form method='post' action='/revoke'><label for='ru'>Demo revocation</label>"
           f"<select id='ru' name='user'>{opts}</select><input name='group' aria-label='group' placeholder='group, e.g. grp-risk-credit'>"
           "<button type='submit'>Revoke membership</button></form>"]
    if note:
        out.append(f"<p role='status'>{esc(note)}</p>")
    if result:
        cls = "card abst" if result["abstained"] else "card"
        out.append(f"<section class='{cls}' aria-live='polite'><p><strong>Status:</strong> {esc(result['status'])}</p>")
        if result["abstained"]:
            out.append(f"<p><strong>Abstained.</strong> {esc(result['abstain_reason'])}</p>")
        else:
            src = result.get("source_authority", "")
            label = ("Source: governing document" if src == "authoritative" else
                     "Source: informational document only, quoted verbatim and not verified against policy")
            out.append(f"<p><strong>Answer:</strong> {esc(result['answer'])}</p>"
                       f"<p data-testid='source-authority'><em>{esc(label)}</em></p><p><strong>Citations</strong></p>")
            for c in result["citations"]:
                out.append(f"<blockquote>{esc(c['doc_id'])} / {esc(c['passage_id'])}: “{esc(c['quote'])}”</blockquote>")
        out.append(f"<p><strong>Trace</strong> (observable steps only; no model reasoning; withheld documents counted, never named)</p>"
                   f"<pre>{esc(json.dumps(result['trace'], indent=1))}</pre></section>")
    out.append("</main></body></html>")
    return "".join(out)


def make_handler(wb: Workbench):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code: int, body: str, ctype: str = "text/html; charset=utf-8"):
            b = body.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(b)))
            self.send_header("X-Workbench-Mode", wb.adapter.describe()["mode"])
            self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'")
            self.end_headers()
            self.wfile.write(b)

        def _form(self) -> dict:
            n = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(min(n, 20000)).decode("utf-8", "replace")
            if self.headers.get("Content-Type", "").startswith("application/json"):
                try:
                    obj = json.loads(raw)
                except ValueError:
                    return {}
                return obj if isinstance(obj, dict) else {}
            return {k: v[0] for k, v in parse_qs(raw).items()}

        def do_GET(self):
            if self.path == "/":
                self._send(200, page(wb))
            elif self.path == "/healthz":
                self._send(200, json.dumps(wb.adapter.describe()), "application/json")
            else:
                self._send(404, "not found", "text/plain")

        def do_POST(self):
            f = self._form()
            if self.path == "/ask":
                r = wb.ask(str(f.get("user", "")), str(f.get("question", ""))[:500])
                self._send(200, page(wb, r, r["identity"], r["question"]))
            elif self.path == "/api/ask":
                r = wb.ask(str(f.get("user", "")), str(f.get("question", ""))[:500])
                self._send(200, json.dumps(public_view(r)), "application/json")
            elif self.path == "/revoke":
                try:
                    v = wb.policy.revoke_membership(str(f.get("user", "")), str(f.get("group", "")))
                    note = f"Revoked {f.get('user')} from {f.get('group')}; policy version {v}."
                except (ValueError, KeyError, UnknownIdentity) as e:        # unknown identity or not a direct member
                    note = f"Revocation refused: {e}"
                self._send(200, page(wb, note=note))
            else:
                self._send(404, "not found", "text/plain")
    return H


def make_server(wb: Workbench, port: int = 0) -> ThreadingHTTPServer:
    return ThreadingHTTPServer(("127.0.0.1", port), make_handler(wb))


def serve(wb: Workbench, port: int) -> None:
    srv = make_server(wb, port)
    print(f"Serving on http://127.0.0.1:{srv.server_address[1]}/  (Ctrl-C to stop)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
