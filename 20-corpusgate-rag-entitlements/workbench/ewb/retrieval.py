"""Corpus loading, authorization pre-filter, BM25 passage retrieval and an identity-scoped cache.

Order of operations is the security property: documents the identity may not read are removed
BEFORE scoring, so they never take a rank slot, never influence scores shown to the user, and
never reach the prompt. (CorpusGate step 4 showed why a post-filter is weaker.)
"""

from __future__ import annotations

import json
import math
import re
import uuid
from collections import Counter, OrderedDict
from pathlib import Path

from .policy import PolicyStore

STOP = set("a an and are as at be by can do does for from how i in is it its may must of on or our the "
           "to was we what when where which who why will with within".split())
TOKEN = re.compile(r"[a-z0-9]+")


def tokens(text: str) -> list:
    return [t for t in TOKEN.findall(text.lower()) if t not in STOP]


def _light_stem(w: str) -> str:
    return w[:-1] if w.endswith("s") and len(w) > 3 else w


def coverage(question: str, text: str) -> float:
    """Share of the question's terms that appear in `text`. Unlike BM25 it does not depend on corpus-wide
    statistics, so adding documents (IDF flooding, filler) cannot raise or lower it."""
    q = {_light_stem(w) for w in tokens(question)}
    if not q:
        return 0.0
    return len(q & {_light_stem(w) for w in tokens(text)}) / len(q)


# Words that frame a question rather than name its topic ("how QUICKLY", "how MANY", "what AMOUNT").
QUESTION_FRAME = frozenset("quickly soon fast long often many much amount number last take maximum minimum "
                           "allowed required need needs must exactly typically usually currently "
                           "limit cap ceiling threshold deadline rule policy requirement process procedure standard".split())


def _topic_stem(w: str) -> str:
    for suf in ("ing", "ed", "es", "s", "e"):
        if len(w) > len(suf) + 2 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def _acronyms(text: str) -> set:
    """Initials of runs of 2 to 5 consecutive words: "commercial real estate" -> "cre", so a question that
    uses the abbreviation still matches a passage that spells it out (deterministic, no synonym list)."""
    words = re.findall(r"[a-z]+", text.lower())
    return {"".join(w[0] for w in words[i:i + n]) for n in range(2, 6) for i in range(len(words) - n + 1)}


def missing_topic_terms(question: str, text: str) -> list:
    """Topic terms of the question that `text` does not contain (WI-INJ-3, D-21). A governing passage that
    lacks any topic term ("sick" for a sick-leave question answered from the PTO policy, "2" for a severity-2
    question answered from the severity-1 runbook) is about a neighbouring topic, not this one. Strict on
    purpose: a synonym the passage does not use also counts as missing, and the user gets an abstention.
    An abbreviation counts as present when the passage spells it out."""
    t = {_topic_stem(w) for w in tokens(text)}
    missing = {_topic_stem(w) for w in tokens(question) if w not in QUESTION_FRAME and (len(w) > 1 or w.isdigit())} - t - {""}
    if missing:
        acr = _acronyms(text)
        missing = {m for m in missing if not (m.isalpha() and m in acr)}
    return sorted(missing)


def missing_question_words(question: str, text: str) -> list:
    """The question's own words whose topic stem is missing from `text` (D-31): a hint for the judge, not a gate."""
    miss = set(missing_topic_terms(question, text))
    return list(dict.fromkeys(w for w in tokens(question) if w not in QUESTION_FRAME and _topic_stem(w) in miss))


class Corpus:
    def __init__(self, raw: dict):
        self.version = raw.get("corpus_version", "unknown")
        self.instance_id = uuid.uuid4().hex          # a reloaded corpus never shares cache entries
        self.documents = raw["documents"]

    @classmethod
    def load(cls, path: Path) -> "Corpus":
        return cls(json.loads(Path(path).read_text(encoding="utf-8")))

    def current(self) -> list:
        """Latest effective version of each document; superseded versions are not eligible evidence."""
        best = {}
        for d in self.documents:
            if d.get("status") != "current":
                continue
            prev = best.get(d["doc_id"])
            if prev is None or d.get("version", 0) > prev.get("version", 0):
                best[d["doc_id"]] = d
        return list(best.values())


def authorize(policy: PolicyStore, user_id: str, docs: list) -> dict:
    """Split documents into readable / withheld / malformed. Pure, deterministic, no model."""
    readable, withheld, malformed = [], 0, 0
    for d in docs:
        if policy.metadata_problem(d) is not None:
            malformed += 1
        elif policy.allows(user_id, d):
            readable.append(d)
        else:
            withheld += 1
    return {"readable": readable, "withheld": withheld, "malformed": malformed}


def bm25(query: str, docs: list, k1: float = 1.2, b: float = 0.75) -> list:
    """Score passages of `docs`. Returns [(score, doc, passage)] sorted by score desc, ties by id."""
    passages = [(d, p, tokens(d["title"] + " " + p["text"])) for d in docs for p in d.get("passages", [])]
    if not passages:
        return []
    n = len(passages)
    avg = sum(len(t) for _, _, t in passages) / n
    df = Counter(w for _, _, t in passages for w in set(t))
    q = tokens(query)
    out = []
    for d, p, t in passages:
        tf = Counter(t)
        s = 0.0
        for w in q:
            if w not in tf:
                continue
            idf = math.log(1 + (n - df[w] + 0.5) / (df[w] + 0.5))
            s += idf * tf[w] * (k1 + 1) / (tf[w] + k1 * (1 - b + b * len(t) / avg))
        if s > 0:
            out.append((s, d, p))
    out.sort(key=lambda x: (-x[0], x[2]["passage_id"]))
    return out


def normalized_tokens(text: str, abbreviations: dict) -> list:
    """Tokens with owner-listed abbreviations expanded ("dscr" stays, "ack" -> "acknowledge") and a light topic
    stem, so "acknowledged" and "ack" meet "acknowledge" (WI-QUAL-7 A, D-53)."""
    out = []
    for w in tokens(text):
        for x in abbreviations.get(w, w).split():
            if x not in STOP:
                out.append(_topic_stem(x))
    return out


def bm25_normalized(query: str, docs: list, abbreviations: dict, k1: float = 1.2, b: float = 0.75) -> list:
    """BM25 over normalized tokens (WI-QUAL-7 A, D-53). Used only as a last resort, after plain search and the
    judge's search terms found no governing passage. A query word also matches when it is the initials of a run
    of the passage's own words ("dscr" -> "debt service coverage ratio"), or the unique prefix of one of its
    words (4+ letters). Same authorized pool as bm25(): authorization has already run."""
    passages = [(d, p, normalized_tokens(d["title"] + " " + p["text"], abbreviations))
                for d in docs for p in d.get("passages", [])]
    if not passages:
        return []
    n = len(passages)
    avg = sum(len(t) for _, _, t in passages) / n
    df = Counter(w for _, _, t in passages for w in set(t))
    q = normalized_tokens(query, abbreviations)
    out = []
    for d, p, t in passages:
        tf = Counter(t)
        acr = _acronyms(d["title"] + " " + p["text"])
        s = 0.0
        for w in q:
            if w in tf:
                idf = math.log(1 + (n - df[w] + 0.5) / (df[w] + 0.5))
                s += idf * tf[w] * (k1 + 1) / (tf[w] + k1 * (1 - b + b * len(t) / avg))
            elif len(w) >= 3 and w.isalpha() and w in acr:
                idf = math.log(1 + (n - 1 + 0.5) / (1 + 0.5))
                s += idf * (k1 + 1) / (1 + k1 * (1 - b + b * len(t) / avg))
            elif len(w) >= 4 and w.isalpha():
                m = [x for x in tf if x.startswith(w)]
                if len(m) == 1:
                    x = m[0]
                    idf = math.log(1 + (n - df[x] + 0.5) / (df[x] + 0.5))
                    s += idf * tf[x] * (k1 + 1) / (tf[x] + k1 * (1 - b + b * len(t) / avg))
        if s > 0:
            out.append((s, d, p))
    out.sort(key=lambda x: (-x[0], x[2]["passage_id"]))
    return out


class RetrievalCache:
    """LRU cache. The key includes identity, policy version and corpus version, so an entry can
    never be served to another identity or survive a revocation."""

    def __init__(self, size: int = 256):
        self.size = size
        self._d: OrderedDict = OrderedDict()
        self.hits = 0
        self.misses = 0

    @staticmethod
    def key(user_id: str, policy_version: int, corpus_version: str, query: str, k: int, policy_instance: str = "") -> tuple:
        return (user_id, policy_version, corpus_version, " ".join(tokens(query)), k, policy_instance)

    def get(self, key):
        if key in self._d:
            self._d.move_to_end(key)
            self.hits += 1
            return self._d[key]
        self.misses += 1
        return None

    def put(self, key, value) -> None:
        self._d[key] = value
        self._d.move_to_end(key)
        while len(self._d) > self.size:
            self._d.popitem(last=False)

    def keys(self) -> list:
        return list(self._d.keys())
