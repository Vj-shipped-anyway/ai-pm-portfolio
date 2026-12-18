"""Adapter contract tests against a local stub OpenAI-compatible server (no real model)."""
import json
import socket
import time
import unittest

from ewb.adapters import LocalOpenAICompatibleAdapter
from tests.helpers import ScriptedAdapter, StubModelServer, wb

Q = ("ana.retail", "How quickly must card disputes be acknowledged?")


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


class TestRealLocalAdapterContract(unittest.TestCase):
    def test_F07_timeout(self):
        """WB-F07: endpoint sleeps past the timeout -> model_timeout, mode stays REAL_LOCAL, no fallback."""
        srv = StubModelServer("sleep", sleep_s=3.0)
        try:
            a = LocalOpenAICompatibleAdapter(srv.url, model="stub-model", timeout_s=1.0)
            t0 = time.time()
            r = wb(a).ask(*Q)
            self.assertLess(time.time() - t0, 2.5)
            self.assertEqual(r["status"], "model_timeout")
            self.assertEqual(r["mode"], "REAL_LOCAL")
            self.assertTrue(r["abstained"])
            self.assertEqual(r["answer"], "")
            m = next(t for t in r["trace"] if t["step"] == "model")
            self.assertEqual(m["fallback"], "none")
        finally:
            srv.close()

    def test_F07_unavailable(self):
        """WB-F07: closed port -> model_unavailable, no fallback."""
        a = LocalOpenAICompatibleAdapter(f"http://127.0.0.1:{free_port()}", model="x", timeout_s=2.0)
        r = wb(a).ask(*Q)
        self.assertEqual(r["status"], "model_unavailable")
        self.assertEqual(r["mode"], "REAL_LOCAL")
        self.assertTrue(r["real_inference"])
        self.assertEqual(r["answer"], "")

    def test_F07_model_id_lookup_failure_is_unavailable(self):
        a = LocalOpenAICompatibleAdapter(f"http://127.0.0.1:{free_port()}", timeout_s=2.0)
        self.assertEqual(wb(a).ask(*Q)["status"], "model_unavailable")

    def test_F06_endpoint_returns_non_json(self):
        srv = StubModelServer("garbage")
        try:
            r = wb(LocalOpenAICompatibleAdapter(srv.url, model="stub-model")).ask(*Q)
            self.assertEqual(r["status"], "model_output_invalid")
        finally:
            srv.close()

    def test_request_shape_and_identity_recorded(self):
        """WB-C02 (contract part): request carries schema-constrained JSON; result records model and host."""
        content = json.dumps({"answer": "5 business days", "abstain": False, "citations": [
            {"doc_id": "D001", "passage_id": "D001v2-p1", "quote": "within 5 business days of receipt"}]})
        srv = StubModelServer("ok", content=content)
        try:
            r = wb(LocalOpenAICompatibleAdapter(srv.url)).ask(*Q)
            self.assertEqual(r["status"], "answered")
            self.assertEqual(r["model"]["model_id"], "stub-model")
            self.assertEqual(r["model"]["endpoint_host"], "127.0.0.1")
            req = srv.requests[0]
            self.assertEqual(req["temperature"], 0.0)
            self.assertEqual(req["response_format"]["type"], "json_object")
            self.assertIn("hardware", r)
        finally:
            srv.close()


class TestMalformedOutputsThroughPipeline(unittest.TestCase):
    def test_F06_each_malformed_output_becomes_abstention(self):
        for raw in ["", "Sure! The answer is 5 days.", "null", '{"answer": 5}', '{"abstain": false, "answer": "x"}',
                    '{"abstain": false, "answer": "x", "citations": [{"doc_id": 1}]}', None]:
            r = wb(ScriptedAdapter(raw)).ask(*Q)
            self.assertTrue(r["abstained"], raw)
            self.assertIn(r["status"], ("model_output_invalid", "citation_invalid"), raw)

    def test_F05_unsupported_citation_through_pipeline(self):
        raw = json.dumps({"abstain": False, "answer": "60 days", "citations": [
            {"doc_id": "D001", "passage_id": "D001v2-p1", "quote": "acknowledged within 60 days"}]})
        r = wb(ScriptedAdapter(raw)).ask(*Q)
        self.assertEqual(r["status"], "citation_invalid")
        self.assertEqual(r["answer"], "")


if __name__ == "__main__":
    unittest.main()
