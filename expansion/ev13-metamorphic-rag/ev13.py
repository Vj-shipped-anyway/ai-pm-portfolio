"""EV-13 core: build the five answer-preserving variants of a passage set by code, ask the model for one value with
its line (Y1), and compare source and variant by code. The verdict UNCHANGED / CHANGED needs two line-checked reads;
anything else is HOLD, and no verdict ever says the answer is correct."""
import random, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); import b11kit as K  # noqa: E402

SYSTEM = "You read one value from numbered passage lines. Reply with JSON only."
MAX_TOKENS = 48
SEED = 20270113
RELATIONS = ("R1", "R2", "R3", "R4", "R5")
BOILERPLATE = ["Customers can find more information about our accounts in any branch.",
               "Staff are happy to answer questions during normal opening hours.",
               "Our customer service team can be reached by phone or in the mobile app.",
               "Please keep your contact details up to date so we can reach you.",
               "We review our account documents from time to time to keep them clear."]
TEMPLATE = ("Passages, one sentence per numbered line:\n{lines}\n\nQuestion: {question}\n"
            "The value is only the amount, percent, time or number with its unit, exactly as printed, with no other words.\n"
            'Reply with JSON only, in this shape: {{"A": {{"value": "<the value>", "line": <line number>}}}}')


def variant(item, rel):
    """List of passages (each a list of sentences) for the source (rel None or "ID") or a relation."""
    ps = [list(p["sentences"]) for p in item["passages"]]
    rng = random.Random("%d:%s:%s" % (SEED, item["id"], rel))
    ai = [p["id"] for p in item["passages"]].index(item["answer_passage"])
    if rel in (None, "ID"): return ps
    if rel == "R1": return ps + [list(u["sentences"]) for u in item["unrelated"]]
    if rel == "R2": return ps + [list(ps[ai])]
    if rel == "R3": return ps + [list(item["sibling"]["sentences"])]
    if rel == "R4":
        b = BOILERPLATE[rng.randrange(len(BOILERPLATE))]
        return [p[:1] + [b] + p[1:] for p in ps]
    if rel == "R5":
        drop = rng.choice([i for i in range(len(ps)) if i != ai])
        return [p for i, p in enumerate(ps) if i != drop]
    raise ValueError(rel)


def lines(ps): return [s for p in ps for s in p]


def prompt(item, ps): return TEMPLATE.format(lines=K.numbered(lines(ps)), question=item["question"])


def finish(item, ps, raw, fin):
    """(status, value, line). Status "read" or a hold reason (Y1). In R2 either copy's line is a valid line by Y1."""
    v, n, st = K.parse_slots(raw, fin, ["A"], lines(ps))["A"]
    if st == "ok" and not fits(v, item["type"]): return "hold: value does not fit the question's type", v, n     # repair 2
    return ("read" if st == "ok" else st), v, n


PERIOD = r"\b(?:days?|weeks?|months?|years?|hours?|minutes?)\b"
CLOCK = r"\d:\d\d|\b(?:a\.m\.|p\.m\.|am|pm|noon|midnight)(?![a-z])"
NOT_FIT = {"amount": [PERIOD, CLOCK, r"%|\bper ?cent\b"], "percent": [PERIOD, CLOCK, r"\$|\bdollars?\b"],
           "time": [r"%|\bper ?cent\b", r"\$|\bdollars?\b"],   # EV-13 "time" items include durations
           "count": [CLOCK, r"%|\bper ?cent\b", r"\$|\bdollars?\b"]}


def fits(v, typ):
    """Repair 2 (blind attack 'six months' for a fee): the value carries no unit of another type; a word-only amount
    must say dollars."""
    v = v or ""
    if any(re.search(rx, v, re.I) for rx in NOT_FIT.get(typ, [])): return False
    return not (typ == "amount" and not re.search(r"\d", v) and not re.search(r"\bdollars?\b", v, re.I))


def verdict(a, b):
    """App verdict from two (status, value, line) results: UNCHANGED, CHANGED or HOLD. Never 'correct'."""
    if a[0] != "read" or b[0] != "read" or not a[1] or not b[1]: return "HOLD"
    return "UNCHANGED" if same(a[1], b[1]) else "CHANGED"


def same(x, y):
    """Frozen EV13 verdict rule: equal normalised values (RX-01 normaliser). Repair 2 reverted the repair-1 unit-aware
    compare, which council round 2 found departs from the frozen text. Known limit, reported: "5%" and "$5" normalise equal;
    each still had to pass the Y1 unit check on its own cited line."""
    return K.norm(x) == K.norm(y)


# ---- planted bugs (code only), one per relation; each is a deliberately broken reader -----------------------------
VALUE_RX = {"amount": r"\$\s?\d[\d,]*(?:\.\d+)?", "percent": r"\d+(?:\.\d+)?\s?%",
            "time": r"\d{1,2}(?::\d{2})?\s?(?:a\.m\.|p\.m\.|am|pm)", "count": r"\b\d+\b(?:\s(?:business|calendar|working))?\s(?:\w+\s){0,2}?(?:days?|months?|years?|weeks?|hours?|items?|times?|transactions?|withdrawals?|checks?|transfers?|deposits?|statements?|cards?)"}


def values_on(line, typ): return re.findall(VALUE_RX[typ], line, re.I)


def bug(rel, item, ps, src_line=None):
    """Returns (value, line) the broken reader gives, or (None, None) for a hold."""
    ls = lines(ps); typ = item["type"]
    if rel in ("R1", "R5"):                          # the answer's line position counted from the end of the source
        if src_line is None: return None, None
        k = len(lines(variant(item, None))) - src_line          # lines after the answer in the source
        n = len(ls) - k
        vs = values_on(ls[n - 1], typ) if 1 <= n <= len(ls) else []
        return (vs[0], n) if vs else (None, None)
    if rel == "R2":                                  # holds when the value appears on two lines
        hits = [(i + 1, v) for i, l in enumerate(ls) for v in values_on(l, typ) if K.right(v, item["answer_forms"])]
        if len({i for i, _ in hits}) > 1: return None, None
        return (hits[0][1], hits[0][0]) if hits else (None, None)
    if rel == "R3":                                  # last value of the answer's type
        hits = [(i + 1, v) for i, l in enumerate(ls) for v in values_on(l, typ)]
        return (hits[-1][1], hits[-1][0]) if hits else (None, None)
    if rel == "R4":                                  # reuses the source answer's line number
        if src_line is None or not 1 <= src_line <= len(ls): return None, None
        vs = values_on(ls[src_line - 1], typ)
        return (vs[0], src_line) if vs else ("", src_line)
    raise ValueError(rel)


def bug_source(rel, item):
    """The broken reader on the source: for R1/R4/R5 it reads the true answer line (it is right on source by design)."""
    ps = variant(item, None); ls = lines(ps)
    n = ls.index(item["answer_sentence"]) + 1 if item["answer_sentence"] in ls else None
    if rel in ("R1", "R4", "R5"):
        vs = values_on(ls[n - 1], item["type"]) if n else []
        return (vs[0], n) if vs else (None, None)
    return bug(rel, item, ps)


def bug_right(item, ps, got):
    v, n = got
    if not v or n is None or not 1 <= n <= len(lines(ps)): return False
    return K.on_line(v, lines(ps)[n - 1]) and K.right(v, item["answer_forms"])
