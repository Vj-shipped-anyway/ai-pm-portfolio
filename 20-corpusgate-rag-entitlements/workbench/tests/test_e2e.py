"""End-to-end tests in FIXTURE mode: pipeline, CLI and UI."""
import io
import json
import subprocess
import sys
import unittest
import urllib.parse
import urllib.request
from contextlib import redirect_stdout
from pathlib import Path

from ewb.__main__ import main
from ewb.pipeline import DEFAULT_POLICY
from ewb.policy import PolicyStore
from ewb.server import make_server
from tests.helpers import wb

ROOT = Path(__file__).resolve().parent.parent
CRE = "What is the commercial real estate concentration limit?"


class TestWorkflows(unittest.TestCase):
    def test_F01_authorized_answering(self):
        w = wb()
        r = w.ask("ana.retail", "How quickly must card disputes be acknowledged?")
        self.assertEqual(r["status"], "answered")
        self.assertIn("5 business days", r["answer"])
        for c in r["citations"]:
            doc = next(d for d in w.corpus.current() if d["doc_id"] == c["doc_id"])
            self.assertTrue(w.policy.allows("ana.retail", doc))

    def test_F02_different_permissions_different_results(self):
        w = wb()
        p = PolicyStore.load(DEFAULT_POLICY)
        docsets = {}
        for u in ("raj.credit", "ana.retail", "cole.contractor", "mei.aml"):
            r = w.ask(u, "What limits apply to card transactions and commercial real estate loans?")
            docsets[u] = {e["doc_id"] for e in r.get("evidence", [])}
            for d in docsets[u]:
                doc = next(x for x in w.corpus.current() if x["doc_id"] == d)
                self.assertTrue(p.allows(u, doc), (u, d))
        self.assertGreaterEqual(len({frozenset(v) for v in docsets.values()}), 3, docsets)
        self.assertEqual(w.ask("raj.credit", CRE)["status"], "answered")
        self.assertTrue(w.ask("ana.retail", CRE)["abstained"])
        self.assertTrue(w.ask("cole.contractor", CRE)["abstained"])

    def test_F03_abstention_restricted_and_missing(self):
        w = wb()
        for u, q in [("ana.retail", "What single-name limit exception did the credit committee approve?"),
                     ("mei.aml", "What is the bank's parental leave policy for contractors?")]:
            r = w.ask(u, q)
            self.assertTrue(r["abstained"], (u, q))
            blob = json.dumps({k: v for k, v in r.items() if k != "question"})
            for leak in ("D004", "Credit committee", "CANARY", "40 million"):
                self.assertNotIn(leak, blob)

    def test_S05_revocation(self):
        """WB-S05"""
        w = wb()
        q = "What debt service coverage ratio do CRE loans require?"
        r1 = w.ask("raj.credit", q)
        self.assertIn("D016", [c["doc_id"] for c in r1["citations"]])
        v1 = w.policy.version
        w.policy.revoke_membership("raj.credit", "grp-risk-credit")
        self.assertEqual(w.policy.version, v1 + 1)
        r2 = w.ask("raj.credit", q)
        self.assertNotIn("D016", json.dumps(r2.get("evidence", [])))
        self.assertNotIn("D016", [c["doc_id"] for c in r2["citations"]])

    def test_S05_document_acl_change(self):
        w = wb()
        q = "How long are customer account records retained?"
        self.assertEqual(w.ask("cole.contractor", q)["status"], "answered")
        w.policy.set_document_acl("D017", ["grp-all-staff", "-grp-contractors"])
        self.assertTrue(w.ask("cole.contractor", q)["abstained"])


class TestSurfacesShowMode(unittest.TestCase):
    def test_F09_cli_json_and_trace(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            main(["ask", "--user", "ana.retail", "--json", "How quickly must card disputes be acknowledged?"])
        out = buf.getvalue()
        self.assertIn("[MODE: FIXTURE]", out)
        res = json.loads(out[out.index("{"):])
        self.assertEqual(res["mode"], "FIXTURE")
        self.assertFalse(res["real_inference"])
        self.assertNotIn("_prompt_messages", res)

    def test_F09_real_local_refuses_without_config(self):
        env = {"PATH": "/usr/bin:/bin"}
        p = subprocess.run([sys.executable, "-m", "ewb", "--mode", "REAL_LOCAL", "ask", "--user", "ana.retail", "q"],
                           cwd=ROOT, env=env, capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)
        self.assertIn("refused", p.stderr)
        self.assertNotIn("FIXTURE", p.stdout)

    def test_F11_ui(self):
        """WB-F09 + WB-F11: UI shows mode, demo-identity notice, answer, citations, trace; escapes input."""
        srv = make_server(wb(), 0)
        import threading
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{srv.server_address[1]}"
        try:
            home = urllib.request.urlopen(base + "/").read().decode()
            self.assertIn("MODE: FIXTURE", home)
            self.assertIn("DEMO IDENTITY", home)
            data = urllib.parse.urlencode({"user": "ana.retail",
                                           "question": "How quickly must card disputes be acknowledged?"}).encode()
            resp = urllib.request.urlopen(base + "/ask", data=data)
            self.assertEqual(resp.status, 200)
            self.assertEqual(resp.headers["X-Workbench-Mode"], "FIXTURE")
            page = resp.read().decode()
            for s in ("MODE: FIXTURE", "DEMO IDENTITY", "Answer:", "D001v2-p1", "Trace"):
                self.assertIn(s, page)
            data = urllib.parse.urlencode({"user": "ana.retail",
                                           "question": "How quickly must card disputes be acknowledged? <script>x</script>"}).encode()
            page = urllib.request.urlopen(base + "/ask", data=data).read().decode()   # abstains (topic terms); still escaped
            self.assertNotIn("<script>x</script>", page)
            api = json.loads(urllib.request.urlopen(urllib.request.Request(
                base + "/api/ask", data=json.dumps({"user": "raj.credit", "question": CRE}).encode(),
                headers={"Content-Type": "application/json"})).read())
            self.assertEqual(api["mode"], "FIXTURE")
            self.assertEqual(api["status"], "answered")
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main()
