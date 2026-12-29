"""One interface to a language model, five places it can run. Standard library only.

    connect()                       find a model already running on this machine
    connect("ollama", "qwen2.5:7b") or say which one
    connect("claude")               hosted models are used only when you name them, because they cost money

Every app asks for JSON in a fixed shape, so the code around the model can check the answer.
There is no stand-in: if no model is connected, connect() raises EngineError and says how to fix it.
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request



def _address(text, port):
    """Ollama's own setting may be 0.0.0.0 or a bare host. Turn either into an address we can call."""
    u = urllib.parse.urlsplit(text if "//" in text else "http://" + text)
    if u.scheme == "https":
        return text.rstrip("/")
    return "http://%s:%d" % ("127.0.0.1" if u.hostname in (None, "0.0.0.0", "::") else u.hostname, u.port or port)


OLLAMA = _address(os.environ.get("OLLAMA_HOST") or "127.0.0.1", 11434)
LLAMACPP = _address(os.environ.get("ENGINE_URL") or "127.0.0.1", 8080)
DIRECT = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # a local model is never called through a company proxy

HOSTED = {  # provider: (environment variable with the key, default model)
    "claude": ("ANTHROPIC_API_KEY", "claude-opus-5-6"),
    "openai": ("OPENAI_API_KEY", None),       # name the model yourself: --model
    "gemini": ("GEMINI_API_KEY", "gemini-3.8-flash"),
}

HELP = """No engine is connected. Pick one:

  Free, on this machine
    1. Install Ollama from https://ollama.com and run:  ollama pull qwen2.5:7b
    2. Run the app again. It finds the model by itself.
    Or start any llama.cpp server on port 8080 (set ENGINE_URL for another address).

  Hosted, billed by the provider
    export ANTHROPIC_API_KEY=...   then add  --engine claude
    export GEMINI_API_KEY=...      then add  --engine gemini
    export OPENAI_API_KEY=...      then add  --engine openai --model <model id>"""


class EngineError(RuntimeError):
    """The model could not be reached, declined, or returned something that is not the JSON we asked for."""


def to_schema(shape):
    """Turn the short form used in the apps into JSON Schema.

    str, int, float, bool        a value of that type
    ("APPROVE", "HOLD")          one of these strings
    [shape]                      a list
    {"name": shape, ...}         an object; every key is required
    """
    if isinstance(shape, dict):
        return {"type": "object", "properties": {k: to_schema(v) for k, v in shape.items()},
                "required": list(shape), "additionalProperties": False}
    if isinstance(shape, list):
        return {"type": "array", "items": to_schema(shape[0])}
    if isinstance(shape, tuple):
        return {"type": "string", "enum": list(shape)}
    return {"type": {str: "string", int: "integer", float: "number", bool: "boolean"}[shape]}


def bounded(schema):
    """The same schema with an end to every list. A small local model can otherwise add items for ever."""
    if schema["type"] == "array":
        return dict(schema, items=bounded(schema["items"]), maxItems=12)
    if schema["type"] == "object":
        return dict(schema, properties={k: bounded(v) for k, v in schema["properties"].items()})
    return schema


def fits(shape, value):
    """True when a parsed reply really has the shape we asked for. Never trust the server to have enforced it."""
    if isinstance(shape, dict):
        return isinstance(value, dict) and set(shape) <= set(value) and all(fits(s, value[k]) for k, s in shape.items())
    if isinstance(shape, list):
        return isinstance(value, list) and all(fits(shape[0], v) for v in value)
    if isinstance(shape, tuple):
        return value in shape
    if shape is float:
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if shape is int:
        return isinstance(value, int) and not isinstance(value, bool)
    return isinstance(value, shape)


def _open(req, url, timeout):
    here = urllib.parse.urlsplit(url).hostname in ("127.0.0.1", "localhost", "::1")
    return (DIRECT.open if here else urllib.request.urlopen)(req, timeout=timeout)


def _post(url, body, headers=None, timeout=900):
    req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json", **(headers or {})})
    try:
        with _open(req, url, timeout) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise EngineError("the model server answered %d: %s" % (e.code, e.read()[:300].decode("utf-8", "replace"))) from None
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
        raise EngineError("could not get an answer from %s: %s" % (url.split("/")[2], e)) from None


def _get(url, timeout=60):
    try:
        with _open(url, url, timeout) as r:
            return json.loads(r.read())
    except (urllib.error.URLError, OSError, ValueError):
        return None


class Engine:
    """A connected model. reply() takes the conversation and a shape, and returns the parsed JSON."""

    def __init__(self, provider, model):
        self.provider, self.model = provider, model
        self.local = provider in ("ollama", "llamacpp")

    @property
    def label(self):
        return "%s, %s" % (self.model, "on this machine" if self.local else "hosted by " + self.provider)

    def reply(self, system, messages, shape):
        schema, start = to_schema(shape), time.time()
        for last_try in (False, True):
            warmer = (0.5,) if last_try and self.local else ()   # at temperature 0 a local model would only repeat itself
            text = getattr(self, "_" + self.provider)(system, messages, schema, *warmer)
            try:
                value = json.loads(text)
            except ValueError:
                value = None
            if fits(shape, value):
                return value, round(time.time() - start, 1)
            if last_try:
                raise EngineError("the model did not return the JSON shape this app needs: %r" % text[:200])

    # ---- one short method per place a model can run ----
    def _ollama(self, system, messages, schema, temperature=0):
        r = _post(OLLAMA + "/api/chat", {"model": self.model, "stream": False, "format": bounded(schema),
                                         "options": {"temperature": temperature, "num_ctx": 16384 if len(json.dumps(messages)) > 14000 else 8192},
                                         "messages": [{"role": "system", "content": system}] + messages})
        return r["message"]["content"]

    def _chat(self, url, key, system, messages, extra):
        r = _post(url, {"model": self.model, "messages": [{"role": "system", "content": system}] + messages, **extra},
                  {"Authorization": "Bearer " + key} if key else None)
        choice = r["choices"][0]
        if choice["message"].get("refusal"):
            raise EngineError("the model declined: %s" % choice["message"]["refusal"])
        if choice.get("finish_reason") == "length":
            raise EngineError("the answer was cut off because it was too long")
        return choice["message"].get("content") or ""

    def _llamacpp(self, system, messages, schema, temperature=0):
        return self._chat(LLAMACPP + "/v1/chat/completions", None, system, messages,
                          {"temperature": temperature, "max_tokens": 1500, "response_format": {"type": "json_object", "schema": bounded(schema)}})

    def _openai(self, system, messages, schema):
        return self._chat("https://api.openai.com/v1/chat/completions", os.environ["OPENAI_API_KEY"], system, messages,
                          {"response_format": {"type": "json_schema", "json_schema": {"name": "reply", "strict": True, "schema": schema}}})

    def _gemini(self, system, messages, schema):
        return self._chat("https://generativelanguage.googleapis.com/v1beta/openai/chat/completions", os.environ["GEMINI_API_KEY"],
                          system, messages, {"response_format": {"type": "json_schema", "json_schema": {"name": "reply", "schema": schema}}})

    def _claude(self, system, messages, schema):
        r = _post("https://api.anthropic.com/v1/messages",
                  {"model": self.model, "max_tokens": 16000, "system": system, "messages": messages,
                   "output_config": {"format": {"type": "json_schema", "schema": schema}}},
                  {"x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01"})
        if r.get("stop_reason") != "end_turn":
            raise EngineError("Claude stopped early: %s" % r.get("stop_reason"))
        return "".join(b["text"] for b in r["content"] if b["type"] == "text")


def connect(provider=None, model=None):
    provider = provider or os.environ.get("ENGINE")
    model = model or os.environ.get("ENGINE_MODEL")
    if provider in HOSTED:
        key, default = HOSTED[provider]
        if not os.environ.get(key):
            raise EngineError("Set %s to use --engine %s." % (key, provider))
        if not (model or default):
            raise EngineError("Name the model for --engine %s, for example with --model." % provider)
        return Engine(provider, model or default)
    if provider in (None, "ollama"):
        tags = _get(OLLAMA + "/api/tags")
        names = [m["name"] for m in (tags or {}).get("models", [])]
        if names:
            pick = model or next((n for n in names if n.startswith("qwen2.5:7b")), names[0])
            return Engine("ollama", pick)
    if provider in (None, "llamacpp"):
        served = _get(LLAMACPP + "/v1/models")
        if served and served.get("data"):
            name = os.path.basename(served["data"][0]["id"])
            return Engine("llamacpp", model or re.sub(r"(-\d+-of-\d+)?\.gguf$", "", name))
    raise EngineError(HELP)
