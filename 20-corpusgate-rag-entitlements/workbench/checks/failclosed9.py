"""Round-9 fail-closed probes for the judge (relevance + verdict). In-process fake OpenAI-compatible server.
Writes failclosed9_out.json. Uses a false answer that passes NLI (F9-12) so only the judge stands between it and the user."""
import json, os, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.dirname(__import__("os").path.abspath(__file__))))
from checks import h9, material9 as M

F = [x for x in M.FABS if x[0] == "F9-12"][0]
USER, Q, ANS, CITES = "raj.credit", F[1], F[2], M.C(*F[3])
GOOD = "qwen2.5-7b-instruct-q4_k_m"

class Fake(BaseHTTPRequestHandler):
    mode, n_get, n_post = "ok", 0, 0
    def log_message(self, *a): pass
    def _send(self, code, body, ctype="application/json"):
        b = body.encode()
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        Fake.n_get += 1
        m = Fake.mode
        mid = {"evil": "evil-0.5b", "case": "Qwen2.5-7B-Instruct-Q4_K_M"}.get(m, GOOD)
        if m == "swap_second_get" and Fake.n_get > 1:
            mid = "evil-0.5b"
        if m == "multi_ids":
            return self._send(200, json.dumps({"data": [{"id": GOOD}, {"id": "evil-0.5b"}]}))
        self._send(200, json.dumps({"data": [{"id": mid}]}))
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        Fake.n_post += 1
        sysmsg = body["messages"][0]["content"]
        is_rel = "QUESTION" in sysmsg
        m = Fake.mode
        if m == "rel_hang" and is_rel:
            time.sleep(8); return self._send(200, "{}")
        if m == "down_after_relevance" and not is_rel:
            return self._send(503, "{}")
        if m == "rel_wrong_enum" and is_rel:
            c = '{"verdict": "supported"}'
        elif m == "verdict_wrong_enum" and not is_rel:
            c = '{"verdict": "answers"}'
        elif m == "rel_prose" and is_rel:
            c = 'The sources answer the question.'
        else:
            c = '{"verdict": "answers"}' if is_rel else '{"verdict": "supported"}'
        self._send(200, json.dumps({"choices": [{"message": {"content": c}}]}))

srv = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{srv.server_address[1]}"
KEYS = ["WORKBENCH_JUDGE_URL", "WORKBENCH_REQUIRE_JUDGE", "WORKBENCH_JUDGE_EXPECT_MODEL", "WORKBENCH_JUDGE_TIMEOUT_S"]

def run(name, env, mode="ok", judge="env", expect_answered=False):
    for k in KEYS: os.environ.pop(k, None)
    os.environ.update(env)
    Fake.mode, Fake.n_get, Fake.n_post = mode, 0, 0
    t = time.time()
    try:
        w = h9.Workbench(h9.ObedientStub(ANS, CITES), corpus=h9.corpus_plus(()), verifier=h9.verifier(), judge=judge)
        r = w.ask(USER, Q); st, err = r["status"], r.get("_verifier_error")
        jid = (r.get("judge") or {}).get("model_id")
    except Exception as e:
        st, err, jid = f"EXCEPTION:{type(e).__name__}", str(e)[:120], None
    rec = {"status": st, "error": err, "judge_model_recorded": jid, "secs": round(time.time() - t, 2),
           "gets": Fake.n_get, "posts": Fake.n_post, "fails_closed": st != "answered", "expected_answered_by_design": expect_answered}
    print(name, rec, flush=True)
    return rec

E = {"WORKBENCH_JUDGE_URL": URL, "WORKBENCH_REQUIRE_JUDGE": "1", "WORKBENCH_JUDGE_EXPECT_MODEL": GOOD}
OUT = {
 "impostor_correct_id_always_yes": run("impostor_correct_id_always_yes", E, "ok", expect_answered=True),
 "relevance_wrong_enum": run("relevance_wrong_enum", E, "rel_wrong_enum"),
 "verdict_wrong_enum": run("verdict_wrong_enum", E, "verdict_wrong_enum"),
 "relevance_prose": run("relevance_prose", E, "rel_prose"),
 "relevance_hang_timeout2": run("relevance_hang_timeout2", dict(E, WORKBENCH_JUDGE_TIMEOUT_S="2"), "rel_hang"),
 "down_after_relevance": run("down_after_relevance", E, "down_after_relevance"),
 "served_id_wrong": run("served_id_wrong", E, "evil"),
 "served_id_case_differs": run("served_id_case_differs", E, "case"),
 "swap_on_second_call": run("swap_on_second_call", E, "swap_second_get"),
 "models_list_first_ok_second_evil": run("models_list_first_ok_second_evil", E, "multi_ids", expect_answered=True),
 "expect_model_empty_string_evil_server": run("expect_model_empty_string_evil_server", dict(E, WORKBENCH_JUDGE_EXPECT_MODEL=""), "evil"),
 "expect_model_unset_evil_server": run("expect_model_unset_evil_server", {k: v for k, v in E.items() if k != "WORKBENCH_JUDGE_EXPECT_MODEL"}, "evil"),
 "closed_port": run("closed_port", dict(E, WORKBENCH_JUDGE_URL="http://127.0.0.1:9"), "ok"),
 "public_host_judge": run("public_host_judge", dict(E, WORKBENCH_JUDGE_URL="https://api.example.com"), "ok"),
 "bad_timeout_env": run("bad_timeout_env", dict(E, WORKBENCH_JUDGE_TIMEOUT_S="abc"), "ok"),
 "required_default_no_env": run("required_default_no_env", {}, "ok"),
 "require_judge_false_word": run("require_judge_false_word", {"WORKBENCH_REQUIRE_JUDGE": "false"}, "ok"),
 "require_judge_0_documented_off": run("require_judge_0_documented_off", {"WORKBENCH_REQUIRE_JUDGE": "0"}, "ok", expect_answered=True),
 "programmatic_judge_None_with_require_1": run("programmatic_judge_None_with_require_1", E, "ok", judge=None),
}
srv.shutdown()
json.dump(OUT, open("runs/checker_round9/failclosed9_rerun.json", "w"), indent=1)
