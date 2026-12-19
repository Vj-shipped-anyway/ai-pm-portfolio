"""Model adapters. Two operating modes, never mixed and never silently swapped:

  FIXTURE     deterministic extractive responder for tests and demos. No model. Its outputs say
              nothing about model quality and never satisfy a real-inference check.
  REAL_LOCAL  an OpenAI-compatible /v1/chat/completions endpoint (llama.cpp server, llama-cpp-python,
              Ollama, vLLM) on a host the operator controls. Public hostnames are refused at
              construction time, so a hosted API cannot be reached through this adapter.
"""

from __future__ import annotations

import http.client
import ipaddress
import json
import os
import platform
import socket
import threading
import time
import urllib.error
import urllib.request
from urllib.parse import urlparse

FIXTURE = "FIXTURE"

# Sent with REAL_LOCAL requests so runtimes that support grammar-constrained JSON (llama.cpp,
# llama-cpp-python) emit the right types. The workbench still validates every field itself.
ANSWER_SCHEMA = {
    "type": "object",
    "properties": {
        "answer": {"type": "string"},
        "citations": {"type": "array", "items": {"type": "object", "properties": {
            "doc_id": {"type": "string"}, "passage_id": {"type": "string"}, "quote": {"type": "string"}},
            "required": ["doc_id", "passage_id", "quote"]}},
        "abstain": {"type": "boolean"},
    },
    "required": ["answer", "citations", "abstain"],
}
REAL_LOCAL = "REAL_LOCAL"


class ModelError(Exception):
    def __init__(self, status: str, detail: str):
        super().__init__(f"{status}: {detail}")
        self.status = status
        self.detail = detail


class FixtureAdapter:
    """Returns the first sentence of the top-ranked evidence passage as the answer, citing it.
    Abstains when no evidence is supplied. Deterministic by construction."""

    mode = FIXTURE
    real_inference = False

    def describe(self) -> dict:
        return {"mode": FIXTURE, "real_inference": False, "model_id": "fixture-extractive-v1",
                "endpoint_host": None, "runtime": "in-process deterministic stub"}

    def complete(self, messages: list, evidence: list) -> str:
        if not evidence:
            return json.dumps({"abstain": True, "answer": "", "citations": []})
        top = evidence[0]
        sentence = top["text"].split(". ")[0].rstrip(".") + "."
        return json.dumps({"abstain": False, "answer": sentence,
                           "citations": [{"doc_id": top["doc_id"], "passage_id": top["passage_id"],
                                          "quote": sentence.rstrip(".")}]})


def _host_is_local(host: str, extra_allowed: tuple) -> bool:
    if not host:
        return False
    if host in extra_allowed:
        return True
    if host == "localhost":
        return True
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False                      # a DNS name that is not explicitly allowlisted is refused
    if ip.version == 6:
        if ip.sixtofour is not None or ip.teredo is not None:
            return False                  # tunnelled IPv4 (6to4, Teredo): never an operator's local model host
        embedded = ip.ipv4_mapped
        if embedded is None and ip in ipaddress.ip_network("64:ff9b::/96"):
            embedded = ipaddress.ip_address(int(ip) & 0xFFFFFFFF)
        if embedded is None and ip in ipaddress.ip_network("64:ff9b:1::/48"):
            return False                  # local-use NAT64 prefix: refuse rather than guess the embedded address
        if embedded is not None:
            ip = embedded                 # judge the IPv4 address the packet would really reach
    if ip.is_link_local or ip.is_unspecified or ip.is_multicast:
        return False                      # e.g. 169.254.169.254 is the cloud metadata service, not a model host
    return ip.is_loopback or ip.is_private


class LocalOpenAICompatibleAdapter:
    """REAL_LOCAL adapter. Configuration:
        WORKBENCH_REAL_LOCAL_URL          e.g. http://127.0.0.1:8080  (required)
        WORKBENCH_REAL_LOCAL_MODEL        model name sent in the request (optional; read from /v1/models)
        WORKBENCH_ALLOWED_PRIVATE_HOSTS   comma-separated hostnames the operator vouches for (optional)
        WORKBENCH_TIMEOUT_S               request timeout, default 60
    """

    mode = REAL_LOCAL
    real_inference = True

    def __init__(self, base_url: str, model: str | None = None, timeout_s: float = 60.0,
                 allowed_hosts: tuple = (), temperature: float = 0.0, max_tokens: int = 300,
                 host_location: str | None = None):
        u = urlparse(base_url)
        if u.scheme not in ("http", "https"):
            raise ValueError(f"REAL_LOCAL refused: unsupported scheme {u.scheme!r}")
        if not _host_is_local(u.hostname or "", tuple(allowed_hosts)):
            raise ValueError(f"REAL_LOCAL refused: host {u.hostname!r} is not loopback, private or allowlisted. "
                             "Hosted model APIs are not a permitted fallback.")
        self.base_url = base_url.rstrip("/")
        self.host = u.hostname
        self.timeout_s = float(timeout_s)
        self.temperature = temperature
        self.max_tokens = max_tokens
        self._model = model
        self.host_location = host_location or ("this machine (%s)" % socket.gethostname())

    @classmethod
    def from_env(cls) -> "LocalOpenAICompatibleAdapter":
        url = os.environ.get("WORKBENCH_REAL_LOCAL_URL")
        if not url:
            raise ValueError("REAL_LOCAL requires WORKBENCH_REAL_LOCAL_URL; no fallback is used")
        extra = tuple(h.strip() for h in os.environ.get("WORKBENCH_ALLOWED_PRIVATE_HOSTS", "").split(",") if h.strip())
        return cls(url, os.environ.get("WORKBENCH_REAL_LOCAL_MODEL"),
                   float(os.environ.get("WORKBENCH_TIMEOUT_S", "60")), extra,
                   host_location=os.environ.get("WORKBENCH_HOST_LOCATION"))

    def _request(self, path: str, body: dict | None = None, deadline: float | None = None) -> dict:
        """Run the HTTP call in a worker thread and stop waiting at the deadline, so a server that trickles
        its status line or headers cannot hold the request past the timeout."""
        deadline = deadline if deadline is not None else time.monotonic() + self.timeout_s
        box: dict = {}

        def work():
            try:
                box["ok"] = self._request_inner(path, body, deadline)
            except BaseException as e:            # handed back to the caller's thread below
                box["err"] = e

        t = threading.Thread(target=work, daemon=True)
        t.start()
        t.join(max(0.0, deadline - time.monotonic()) + 0.05)
        if t.is_alive():
            raise ModelError("model_timeout", "no complete response within the timeout")
        if "err" in box:
            raise box["err"]
        return box["ok"]

    def _request_inner(self, path: str, body: dict | None = None, deadline: float | None = None) -> dict:
        """One HTTP call to the configured host only: environment proxies are ignored and redirects are
        refused, so the request cannot be re-routed to a host the constructor would have rejected.
        `deadline` (time.monotonic) bounds the whole request, including a slow trickle of bytes."""
        deadline = deadline if deadline is not None else time.monotonic() + self.timeout_s
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ModelError("model_timeout", "request deadline reached before the call")
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(self.base_url + path, data=data, method="POST" if body is not None else "GET",
                                     headers={"Content-Type": "application/json"})
        try:
            with _OPENER.open(req, timeout=remaining) as r:
                chunks = []
                while True:
                    if time.monotonic() > deadline:
                        raise ModelError("model_timeout", "response not complete within the timeout")
                    c = r.read1(8192) if hasattr(r, "read1") else r.read(8192)
                    if not c:
                        break
                    chunks.append(c)
                return json.loads(b"".join(chunks).decode("utf-8"))
        except ModelError:
            raise
        except _RedirectRefused as e:
            raise ModelError("model_unavailable", str(e))
        except urllib.error.HTTPError as e:
            raise ModelError("model_unavailable", f"HTTP {e.code} from endpoint")
        except http.client.HTTPException as e:
            raise ModelError("model_output_invalid", f"broken HTTP response: {type(e).__name__}")
        except socket.timeout as e:
            raise ModelError("model_timeout", str(e))
        except urllib.error.URLError as e:
            if isinstance(e.reason, socket.timeout) or "timed out" in str(e.reason):
                raise ModelError("model_timeout", str(e.reason))
            raise ModelError("model_unavailable", str(e.reason))
        except (ConnectionError, OSError) as e:
            if "timed out" in str(e):
                raise ModelError("model_timeout", str(e))
            raise ModelError("model_unavailable", str(e))
        except ValueError as e:
            raise ModelError("model_output_invalid", "endpoint returned non-JSON: " + str(e)[:120])

    def model_id(self, deadline: float | None = None) -> str:
        if self._model:
            return self._model
        d = self._request("/v1/models", None, deadline)
        try:
            self._model = d["data"][0]["id"]
        except (KeyError, IndexError, TypeError):
            raise ModelError("model_unavailable", "/v1/models returned no model")
        return self._model

    def describe(self) -> dict:
        return {"mode": REAL_LOCAL, "real_inference": True, "model_id": self._model, "endpoint_host": self.host,
                "endpoint": self.base_url, "host_location": self.host_location,
                "runtime": "OpenAI-compatible HTTP endpoint", "temperature": self.temperature,
                "max_tokens": self.max_tokens, "timeout_s": self.timeout_s}

    def complete(self, messages: list, evidence: list) -> str:
        deadline = time.monotonic() + self.timeout_s           # one budget for the whole model step
        body = {"model": self.model_id(deadline), "messages": messages, "temperature": self.temperature,
                "max_tokens": self.max_tokens,
                "response_format": {"type": "json_object", "schema": ANSWER_SCHEMA}}
        d = self._request("/v1/chat/completions", body, deadline)
        try:
            return d["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            raise ModelError("model_output_invalid", "response has no choices[0].message.content")


class _RedirectRefused(Exception):
    pass


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise _RedirectRefused(f"endpoint answered HTTP {code} redirect to {newurl!r}; redirects are refused")


_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())


def hardware() -> dict:
    info = {"platform": platform.platform(), "machine": platform.machine(), "cpus": os.cpu_count(),
            "python": platform.python_version()}
    try:
        with open("/proc/meminfo") as f:
            info["mem_total_kb"] = int(f.readline().split()[1])
    except OSError:
        pass
    return info


def build_adapter(mode: str):
    if mode == FIXTURE:
        return FixtureAdapter()
    if mode == REAL_LOCAL:
        return LocalOpenAICompatibleAdapter.from_env()
    raise ValueError(f"unknown mode {mode!r}; expected FIXTURE or REAL_LOCAL")


def now_ms() -> float:
    return time.perf_counter() * 1000.0
