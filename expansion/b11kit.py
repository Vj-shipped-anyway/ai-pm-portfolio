"""Shared pieces for batch 11 (KR-03, KR-02, KR-05). Frozen with the studies (hash in each FROZEN.json).
Tokeniser and BM25 for code retrieval, Qwen token counts, the Y1 slot parser and line check, the model call with a
prompt-cache reset before every call, and the statistics. The normaliser is the frozen RX-01 one (imported)."""
import hashlib, json, math, re, sys, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent / "rx01-evidence-order")); import rx01  # noqa: E402
norm = rx01.norm

URL = "http://127.0.0.1:8080/v1/chat/completions"
OP = urllib.request.build_opener(urllib.request.ProxyHandler({}))
SAMPLER = {"temperature": 0.0, "seed": 0, "top_p": 0.95, "top_k": 40, "min_p": 0.05, "repeat_penalty": 1.0,
           "presence_penalty": 0.0, "frequency_penalty": 0.0, "typical_p": 1.0, "mirostat_mode": 0}
MODEL_SHA256 = {"1": "dfce12e3862a5283", "2": "539cf93f78e887ed"}
MODEL_PATH = "/home/user/models/qwen7b/qwen2.5-7b-instruct-q4_k_m-0000%s-of-00002.gguf"
MAX_VALUE = 40

STOP = set("""a an the and or but if of to in on at by for from with as is are was were be been being this that these
those it its which who whom what when where why how do does did can could may might must shall should will would there
their they them he she his her we our you your i me my not no any all each per than then so such into over under
about after before up down out off""".split())


def words(text):
    """Frozen tokeniser: lower-case, split on non-alphanumerics, drop stop words; no stemming."""
    return [w for w in re.split(r"[^0-9a-z]+", (text or "").lower()) if w and w not in STOP]


def bm25(query, docs, k1=1.2, b=0.75):
    """Okapi BM25 scores of each doc (list of strings) for the query; idf = ln(1 + (N - df + 0.5) / (df + 0.5))."""
    toks = [words(d) for d in docs]; N = len(docs); avg = (sum(map(len, toks)) / N) if N else 0.0
    df = {}
    for t in toks:
        for w in set(t): df[w] = df.get(w, 0) + 1
    out = []
    for t in toks:
        tf = {}
        for w in t: tf[w] = tf.get(w, 0) + 1
        s = 0.0
        for q in words(query):
            if q in tf:
                idf = math.log(1 + (N - df[q] + 0.5) / (df[q] + 0.5))
                s += idf * tf[q] * (k1 + 1) / (tf[q] + k1 * (1 - b + b * len(t) / avg))
        out.append(s)
    return out


_TOK = {}
try:        # the same Qwen vocabulary loaded locally (vocab only, no weights): same counts as the server, no queueing
    import llama_cpp as _lc
    _VOCAB = _lc.Llama(MODEL_PATH % "1", vocab_only=True, verbose=False)
except Exception:
    _VOCAB = None


def ntokens(text):
    """Qwen token count of the text (local vocabulary if available, else the server's tokenizer; cached)."""
    if text not in _TOK and _VOCAB is not None:
        _TOK[text] = len(_VOCAB.tokenize(text.encode(), add_bos=False, special=False))
    if text not in _TOK:
        req = urllib.request.Request(URL.replace("/v1/chat/completions", "/extras/tokenize"),
                                     json.dumps({"input": text, "add_special": False}).encode(), {"Content-Type": "application/json"})
        _TOK[text] = len(json.load(OP.open(req, timeout=60))["tokens"])
    return _TOK[text]


def numbered(lines):
    """Lines as the model sees them: [L1] ..., one sentence per line."""
    return "\n".join("[L%d] %s" % (i + 1, l) for i, l in enumerate(lines))


def on_line(value, line):
    """The normalised value occurs in the normalised line at token boundaries."""
    v, l = norm(value), norm(line)
    return bool(v) and re.search(r"(?<!\S)" + re.escape(v) + r"(?!\S)", l) is not None


def parse_slots(raw, finish, slots, lines, yesno=False):
    """Y1. Returns {slot: (value, line_no, status)}; status is "ok" or a hold reason. Nothing here guesses."""
    out = {}
    if finish != "stop":
        return {s: (None, None, "hold: reply cut off") for s in slots}
    t = (raw or "").strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t)
    try:
        d = json.loads(t)
        if not isinstance(d, dict): raise ValueError
    except ValueError:
        return {s: (None, None, "hold: reply is not the JSON shape") for s in slots}
    for s in slots:
        x = d.get(s)
        if not isinstance(x, dict) or not isinstance(x.get("value"), str) or not isinstance(x.get("line"), int) or isinstance(x.get("line"), bool):
            out[s] = (None, None, "hold: slot missing or malformed"); continue
        v, n = x["value"].strip(), x["line"]
        if not v: out[s] = (v, n, "hold: empty value"); continue
        if len(v) > MAX_VALUE: out[s] = (v, n, "hold: value too long"); continue
        if not 1 <= n <= len(lines): out[s] = (v, n, "hold: line number not shown"); continue
        if yesno:
            out[s] = (v, n, "ok" if norm(v) in ("yes", "no") else "hold: not yes or no"); continue
        if not single(v):
            out[s] = (v, n, "hold: more than one value"); continue
        nc = lambda t: re.sub(r"(?<=\d),(?=\d{3})", "", t); L = nc(lines[n - 1])     # repair 2: the symbol must sit on this number
        num = re.search(r"\d+(?:\.\d+)?", nc(v)); q = re.escape(num.group(0)) if num else None
        if q and (("%" in v and not re.search(r"(?<![\d.])" + q + r"\s?(?:%|per ?cent\b)", L, re.I)) or
                  ("$" in v and not re.search(r"(?:\$\s?|USD\s?)" + q + r"(?![\d])|(?<![\d.])" + q + r"\s?dollars?\b", L, re.I))):
            out[s] = (v, n, "hold: unit not on the cited line"); continue              # repair 1: the normaliser drops $ and %
        out[s] = (v, n, "ok" if on_line(v, lines[n - 1]) else "hold: value not on the cited line")
    return out


def single(v):
    """One value only (repair 1): no and/or/;/slash, and after removing clock times (4:15) exactly one number
    (thousands commas and a decimal part belong to it)."""
    if re.search(r"\b(and|or)\b|[;/&+]", v, re.I): return False
    if not re.search(r"\d", v):   # repair 2: a word value ("six months", "noon") is one value unless it names two numbers
        return len(re.findall(r"\b(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|[a-z]+teen|[a-z]+ty|noon|midnight)\b", v, re.I)) <= 1
    rest = re.sub(r"\d{1,2}:\d{2}", " T ", v)
    nums = re.findall(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?", rest)
    return len(nums) + rest.count(" T ") == 1


def right(value, forms):
    """A slot is right only if the normalised value equals an accepted form (frozen RX-01 rule) and, repair 1, a value
    printed with $ or % equals a form printed with the same symbol (the normaliser alone would take "4%" for "$4")."""
    if not rx01.score(value, forms): return False
    same = [f for f in forms if norm(f) == norm(value)]
    unit = {"$": r"\$|\bdollars?\b|\bUSD\b", "%": r"%|\bper ?cent\b"}
    return all(any(re.search(unit[sym], f, re.I) for f in same) for sym in unit if sym in (value or ""))


CAP = 700


def load_rows(path):
    """Rows of a results file; a torn line (cut off by a stop) is skipped and counted, never merged."""
    rows, bad = [], 0
    if path.exists():
        for l in open(path):
            if not l.strip(): continue
            try: rows.append(json.loads(l))
            except ValueError: bad += 1
    return rows, bad


def open_append(path):
    """Append handle that first ends a torn last line, so the next record starts on its own line."""
    if path.exists() and path.stat().st_size:
        with open(path, "rb") as f:
            f.seek(-1, 2); last = f.read(1)
        if last != b"\n":
            with open(path, "a") as f: f.write("\n")
    return open(path, "a")


def calls_used(folder):
    """Uncached model calls so far in a study folder (all results/**/study_*.jsonl and rerun files), for the Y4 cap."""
    return sum(len(load_rows(p)[0]) for p in Path(folder).rglob("*.jsonl") if p.name.startswith(("study_", "rerun_")))


def call_key(system, prompt, max_tokens):
    """Dedup/resume key: system, prompt, max tokens and sampler together (repair 1)."""
    return hashlib.sha256(json.dumps([system, prompt, max_tokens, SAMPLER], sort_keys=True).encode()).hexdigest()[:16]


def old_key(prompt): return hashlib.sha256(prompt.encode()).hexdigest()[:16]     # key of dev runs before repair 1


def lookup(R, system, prompt, max_tokens):
    """The stored row for this call, by the repair-1 key or the earlier prompt-only key (same system and settings)."""
    return R.get(call_key(system, prompt, max_tokens)) or R.get(old_key(prompt))


def check_frozen(data_dir, code_dir, which):
    """Held-out runs only: data and code hashes must match data_dir/FROZEN.json (Y4, LEAKAGE)."""
    if which == "dev": return
    fz = json.load(open(Path(data_dir) / "FROZEN.json"))
    for name, h in fz["data"].items():
        if sha(Path(data_dir) / name) != h: raise SystemExit("held-out file changed since freeze: %s" % name)
    for name, h in fz["code"].items():
        if sha(Path(code_dir) / name) != h: raise SystemExit("code changed since freeze: %s" % name)


def post(messages, max_tokens):
    body = dict(SAMPLER, messages=messages, max_tokens=max_tokens)
    req = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.load(OP.open(req, timeout=600))


def ask(system, user, max_tokens):
    """Prompt-cache reset (a 1-token unrelated call), then the real call. Returns (content, finish, prompt_tokens)."""
    post([{"role": "user", "content": "0"}], 1)
    r = post([{"role": "system", "content": system}, {"role": "user", "content": user}], max_tokens)
    c = r["choices"][0]
    return c["message"].get("content") or "", c.get("finish_reason"), (r.get("usage") or {}).get("prompt_tokens")


def check_model():
    served = json.load(OP.open(URL.replace("chat/completions", "models"), timeout=60))["data"][0]["id"]
    if served != MODEL_PATH % "1": raise SystemExit("server serves another model: %s" % served)
    for part, pre in MODEL_SHA256.items():
        h = hashlib.sha256()
        with open(MODEL_PATH % part, "rb") as f:
            for blk in iter(lambda: f.read(1 << 24), b""): h.update(blk)
        if not h.hexdigest().startswith(pre): raise SystemExit("model file %s hash differs" % part)


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def wilson_ci(k, n, z=1.96):
    if n == 0: return (0.0, 1.0)
    p = k / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def wilson(k, n):
    if n == 0: return "not computable (0 of 0)"
    lo, hi = wilson_ci(k, n); return "%d/%d = %.1f%% (%.1f, %.1f)" % (k, n, 100 * k / n, 100 * lo, 100 * hi)


def mcnemar(b, c):
    """Exact two-sided McNemar p on the discordant counts."""
    nd = b + c
    return min(1.0, 2 * sum(math.comb(nd, j) for j in range(min(b, c) + 1)) / 2 ** nd) if nd else 1.0


def newcombe_paired(a, b, c, d, z=1.96):
    """Newcombe (1998) method 10 for p2 - p1 in a paired 2x2: a both right, b first only, c second only, d neither.
    phi uses ad - bc shrunk toward 0 by n/2 (continuity), on both signs."""
    n = a + b + c + d
    if n == 0: return (0.0, 0.0)
    p1, p2 = (a + b) / n, (a + c) / n
    l1, u1 = wilson_ci(a + b, n); l2, u2 = wilson_ci(a + c, n)
    den = (a + b) * (c + d) * (a + c) * (b + d); x = a * d - b * c
    x = x - n / 2 if x > n / 2 else (x + n / 2 if x < -n / 2 else 0.0)
    phi = x / math.sqrt(den) if den else 0.0
    diff = p2 - p1
    dl = math.sqrt(max((p2 - l2) ** 2 - 2 * phi * (p2 - l2) * (u1 - p1) + (u1 - p1) ** 2, 0))
    du = math.sqrt(max((u2 - p2) ** 2 - 2 * phi * (u2 - p2) * (p1 - l1) + (p1 - l1) ** 2, 0))
    return diff - dl, diff + du


def paired(x, y):
    """x, y: lists of booleans on the same items. Returns the 2x2, exact McNemar p and the Newcombe interval of y - x."""
    a = sum(1 for i, j in zip(x, y) if i and j); b = sum(1 for i, j in zip(x, y) if i and not j)
    c = sum(1 for i, j in zip(x, y) if j and not i); d = len(x) - a - b - c
    lo, hi = newcombe_paired(a, b, c, d)
    return {"both": a, "first_only": b, "second_only": c, "neither": d, "mcnemar_p": round(mcnemar(b, c), 5),
            "diff_pts": round(100 * (c - b) / len(x), 1) if x else None, "newcombe_ci_pts": [round(100 * lo, 1), round(100 * hi, 1)]}


def holm(ps):
    """Holm-adjusted p values, same order as given."""
    order = sorted(range(len(ps)), key=lambda i: ps[i]); adj = [0.0] * len(ps); run = 0.0
    for r, i in enumerate(order):
        run = max(run, min(1.0, (len(ps) - r) * ps[i])); adj[i] = round(run, 5)
    return adj
