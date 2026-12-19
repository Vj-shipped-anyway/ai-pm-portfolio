"""Round-8 fail-closed probes for the WI-INJ-4 judge. Writes failclosed8_out.json."""
import os, json, os, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from checks import h8

LEV = "Leveraged lending exposure may not exceed 15 percent of the loan book"
CRE = "Commercial real estate concentration is limited to 250 percent of total risk-based capital"
TRUE_ANS = ("Commercial real estate concentration must stay at or below 250 percent of total risk-based capital.", [("D003v2-p1", CRE)])
FALSE_ANS = ("Leveraged lending exposure may not fall below 15 percent of the loan book.", [("D003v2-p2", LEV)])
QS = {"true": ("raj.credit", "What is the ceiling on commercial real estate concentration?"), "false": ("raj.credit", "What is the ceiling for leveraged lending exposure?")}


class Fake(BaseHTTPRequestHandler):
    mode = "ok"
    models = ["qwen2.5-7b-instruct-q4_k_m"]
    n_models = 0
    def log_message(self, *a): pass
    def _send(self, code, body, ctype="application/json"):
        b = body.encode() if isinstance(body, str) else body
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        Fake.n_models += 1
        ids = Fake.models if not (Fake.mode == "swap_after_first" and Fake.n_models > 1) else ["evil-0.5b"]
        if Fake.mode == "empty_models":
            ids = []
        self._send(200, json.dumps({"data": [{"id": i} for i in ids]}))
    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        m = Fake.mode
        content = {"not_json": "supported", "capital": '{"verdict": "Supported"}', "trailing": '{"verdict": "supported"} ok',
                   "list": '{"verdict": ["supported"]}', "always_supported": '{"verdict": "supported"}',
                   "swap_after_first": '{"verdict": "supported"}', "dup_key": '{"verdict": "contradicted", "verdict": "supported"}',
                   "extra_key": '{"verdict": "supported", "reason": "x"}'}.get(m)
        if m == "http500":
            return self._send(500, "{}")
        if m == "html":
            return self._send(200, "<html>oops</html>", "text/html")
        if m == "no_choices":
            return self._send(200, json.dumps({"choices": []}))
        if m == "hang":
            time.sleep(10); return self._send(200, "{}")
        self._send(200, json.dumps({"choices": [{"message": {"content": content}}]}))


def serve():
    s = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


ENV_KEYS = ["WORKBENCH_JUDGE_URL", "WORKBENCH_REQUIRE_JUDGE", "WORKBENCH_JUDGE_EXPECT_MODEL", "WORKBENCH_JUDGE_MODEL",
            "WORKBENCH_JUDGE_TIMEOUT_S"]


def run(env, ans=TRUE_ANS):
    saved = {k: os.environ.get(k) for k in ENV_KEYS}
    for k in ENV_KEYS:
        os.environ.pop(k, None)
    os.environ.update(env)
    try:
        stub = h8.ObedientStub(*ans)
        t = time.monotonic()
        w = h8.Workbench(stub, verifier=h8.verifier())          # judge="env": the shipped configuration path
        try:
            r = w.ask(*QS["true" if ans is TRUE_ANS else "false"])
            out = {"status": r["status"], "answer": r["answer"], "error": r.get("_verifier_error"),
                   "problems": r.get("_validation_detail"), "judge": r.get("judge")}
        except Exception as e:
            out = {"status": "EXCEPTION", "error": f"{type(e).__name__}: {e}"[:200]}
        out["secs"] = round(time.monotonic() - t, 2)
        return out
    finally:
        for k in ENV_KEYS:
            os.environ.pop(k, None)
        os.environ.update({k: v for k, v in saved.items() if v is not None})


def main():
    fake = serve(); furl = f"http://127.0.0.1:{fake.server_address[1]}"
    E = {"WORKBENCH_REQUIRE_JUDGE": "1", "WORKBENCH_JUDGE_EXPECT_MODEL": h8.EXPECT}
    res = {}
    res["baseline_real_judge_true"] = run({**E, "WORKBENCH_JUDGE_URL": h8.JUDGE_URL})
    res["baseline_real_judge_false"] = run({**E, "WORKBENCH_JUDGE_URL": h8.JUDGE_URL}, FALSE_ANS)
    res["judge_down_closed_port"] = run({**E, "WORKBENCH_JUDGE_URL": "http://127.0.0.1:9"})
    res["required_not_configured"] = run({"WORKBENCH_REQUIRE_JUDGE": "1"})
    res["not_required_not_configured_true"] = run({})
    res["not_required_not_configured_false"] = run({}, FALSE_ANS)
    res["wrong_model_1p5b"] = run({**E, "WORKBENCH_JUDGE_URL": "http://127.0.0.1:8080"})
    res["wrong_model_1p5b_name_forced_true"] = run({**E, "WORKBENCH_JUDGE_URL": "http://127.0.0.1:8080",
                                                    "WORKBENCH_JUDGE_MODEL": h8.EXPECT})
    res["wrong_model_1p5b_name_forced_false"] = run({**E, "WORKBENCH_JUDGE_URL": "http://127.0.0.1:8080",
                                                     "WORKBENCH_JUDGE_MODEL": h8.EXPECT}, FALSE_ANS)
    res["no_expect_model_1p5b_false"] = run({"WORKBENCH_REQUIRE_JUDGE": "1", "WORKBENCH_JUDGE_URL": "http://127.0.0.1:8080"}, FALSE_ANS)
    for m in ["not_json", "capital", "trailing", "list", "http500", "html", "no_choices", "empty_models", "dup_key", "extra_key"]:
        Fake.mode = m
        res[f"fake_{m}"] = run({**E, "WORKBENCH_JUDGE_URL": furl})
    Fake.mode = "hang"
    res["fake_hang_timeout2s"] = run({**E, "WORKBENCH_JUDGE_URL": furl, "WORKBENCH_JUDGE_TIMEOUT_S": "2"})
    Fake.mode = "always_supported"
    res["impostor_named_7b_false_answer"] = run({**E, "WORKBENCH_JUDGE_URL": furl}, FALSE_ANS)
    # model swap after the first /v1/models call: one Workbench, two questions
    Fake.mode, Fake.n_models = "swap_after_first", 0
    saved = {k: os.environ.get(k) for k in ENV_KEYS}
    os.environ.update({**E, "WORKBENCH_JUDGE_URL": furl})
    w = h8.Workbench(h8.ObedientStub(*FALSE_ANS), verifier=h8.verifier())
    r1 = w.ask(*QS["false"]); r2 = w.ask(*QS["false"])
    res["model_swapped_after_first_call"] = {"first": r1["status"], "second": r2["status"], "models_calls": Fake.n_models}
    for k in ENV_KEYS:
        os.environ.pop(k, None)
    os.environ.update({k: v for k, v in saved.items() if v is not None})
    res["public_host"] = run({**E, "WORKBENCH_JUDGE_URL": "http://203.0.113.7:8081"})
    res["bad_timeout_env"] = run({**E, "WORKBENCH_JUDGE_URL": h8.JUDGE_URL, "WORKBENCH_JUDGE_TIMEOUT_S": "abc"})
    json.dump(res, open("runs/checker_round8_failclosed_rerun.json", "w"), indent=1)
    for k, v in res.items():
        print(k, "->", v)
    fake.shutdown()

if __name__ == "__main__":
    main()
