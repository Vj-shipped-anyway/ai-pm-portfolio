"""WI-SCOPE-1: policy applicability (design 2, D-35).

A governing passage states a rule for a scope: a product, a population, an event, a channel, a severity, an action.
A question outside that scope must not be answered from it, even when the wording is close ("part-time" against a
full-time rule, "refinance" against an origination rule, "resolve" against a paging rule).

Design 1 (a sibling-value vocabulary) failed checker review: it only knew the words it was written from. Design 2
inverts the default. A passage applies only when every content word of the question is accounted for:

1. Sibling veto (deterministic): the question names another value of one of the passage's constrained dimensions and
   does not name the passage's own value -> does not apply.
2. Closed-world word accounting (deterministic): each content word of the question must appear in the passage, its
   document title, the passage's `in_scope_terms`, or the generic question wording below (with light stemming,
   acronyms and one-letter typos). If every word is accounted for -> applies.
3. Otherwise -> does not apply. Two versions that asked the local 7B judge to settle unaccounted words failed
   calibration (runs/scope_calibration_design2_v1.jsonl: comparing the words with the policy accepted 19 of 42
   out-of-scope probes; runs/scope_calibration_design2_r1.jsonl: listing the question's scope words missed 10 of 63
   and refused 17 of 32 in-scope probes), so the check is deterministic and fails closed. Its cost is usefulness:
   a question that uses a word nobody listed is refused.

A word right after a negation ("not a contractor") is skipped for accounting, since it names what the question is
not about; hyphenated compounds ("card-not-present") are not negations.

Metadata lives in data/scope.json, bound to each passage's text by SHA-256: a changed passage with stale metadata
does not apply until its entry is reviewed. Attacker documents never reach this check: it reads only the question,
authorized governing passages and the static metadata.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "data" / "scope.json"

# Words that frame or carry a question without naming its subject. Kept free of scope-bearing words (products,
# groups, events, actions, record types): those must be accounted for by the passage.
GENERIC = frozenset("""
a an and are as at be been being but by can could did do does doing for from had has have having how i i'm im if in
into is it it's its me my of on or our ours out so than that the their them then there these they this those to
too us was we were what whats what's when where which while who whom whose why will with would you your yours
should shall may might must need needs needed please tell told know knows let lets let's still right correct true
false rule rules policy policies bank bank's banks say says said current currently now today actually exactly just
ok okay question quick hi hey thanks thank wondering curious confirm check checking mean means meant supposed expect
expected hear heard according under regarding about re per each every any some all also yes not no nor same
whether apply applies applied applicable allowed required require requires requirement requirements procedure
process guidance guideline guidelines standard standards number many much long quickly soon fast often amount limit
limits maximum minimum max min cap deadline time get gets got getting go going happen happens there's is there
here someone somebody anyone anybody one ones thing things case situation exact official officially stated state
says written writing document documents doc docs manual handbook internal again remind reminder rough roughly
approximately about around up down over under always anything ask big compared ever everything hard her his
important looking longest most only put read see something stay take team lead wants we're we've that's don't
doesn't isn't aren't hasn't haven't wait yet overall vs versus between enough kick heading use used made meet set
sets point run hold give given onto onwards whole basically generally usually typically normally standard
am owe owed bill billed buy bought pay paid pays start starts started due carry sign signs signed off log fix fixed
initiated calculated working work level target percentage share proportion total large frequently frequency
period window data granted once after before newly kind type sort happen happened
""".split())

# A word right after a negation ("not a contractor", "rather than a renewal") says what the question is NOT
# about; it is skipped for word accounting (the sibling veto still sees it).
_NEGATORS = ("not", "rather than", "instead of", "excluding", "except", "other than")

TOKEN = re.compile(r"[a-z0-9]+(?:'[a-z]+)?")


def _norm(text: str) -> str:
    t = text.lower().replace("’", "'")
    t = re.sub(r"[-/_]", " ", t)
    t = re.sub(r"[^a-z0-9' ]+", " ", t)
    return " " + re.sub(r"\s+", " ", t).strip() + " "


def _stem(w: str) -> str:
    for suf in ("ings", "ing", "ed", "es", "s"):
        if len(w) > len(suf) + 2 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def _words(text: str) -> list:
    return TOKEN.findall(_norm(text))


def _acronyms(words: list) -> set:
    return {"".join(w[0] for w in words[i:i + n]) for n in range(2, 6) for i in range(len(words) - n + 1)}


def _one_edit(a: str, b: str) -> bool:
    if abs(len(a) - len(b)) > 1 or a == b:
        return a == b
    if len(a) > len(b):
        a, b = b, a
    i = 0
    while i < len(a) and a[i] == b[i]:
        i += 1
    return a[i:] == b[i + 1:] or (len(a) == len(b) and a[i + 1:] == b[i + 1:])


class ScopeIndex:
    def __init__(self, raw: dict):
        self.version = raw.get("scope_version", "unknown")
        self.vocabulary = raw["vocabulary"]
        self.passages = raw["passages"]
        self.abbreviations = raw.get("abbreviations", {})
        self._terms = {}
        for dim, values in self.vocabulary.items():
            pairs = [(_norm(t).strip(), v) for v, ts in values.items() for t in ts]
            self._terms[dim] = sorted(set(pairs), key=lambda p: -len(p[0]))   # longest first

    @classmethod
    def load(cls, path: Path | str = DEFAULT_PATH) -> "ScopeIndex":
        return cls(json.loads(Path(path).read_text(encoding="utf-8")))

    # -- layer 1: sibling veto -------------------------------------------------------------------------------
    def mentions(self, question: str, dimension: str) -> list:
        """Values of `dimension` that the question names, as (value, term) pairs; longest phrase claims words first."""
        text = _norm(question)
        found = []
        for term, value in self._terms[dimension]:
            needle = " " + term + " "
            while needle in text:
                found.append((value, term))
                text = text.replace(needle, " " + "#" * len(term) + " ", 1)
        return found

    def veto(self, question: str, constraints: list) -> list:
        conflicts = []
        for c in constraints:
            named = self.mentions(question, c["dimension"])
            own = [v for v, _ in named if v in c["applies"]]
            other = [(v, t) for v, t in named if v not in c["applies"]]
            if other and not own:
                conflicts.extend({"dimension": c["dimension"], "question_names": v, "term": t,
                                  "passage_applies_to": c["applies"]} for v, t in other)
        return conflicts

    # -- layer 2: closed-world word accounting -----------------------------------------------------------------
    def unexplained(self, question: str, passage_id: str, passage_text: str, title: str = "") -> list:
        entry = self.passages.get(passage_id) or {}
        known_words = _words(passage_text + " " + title) + [w for t in entry.get("in_scope_terms", []) for w in _words(t)]
        known = {_stem(w) for w in known_words}
        known |= {w for w in known_words}
        acr = {a for a in _acronyms(_words(passage_text + " " + title)) if len(a) >= 3}   # "pt" is too ambiguous
        out = []
        qwords = _words(question)
        skip = set()
        # Negations are found in the raw text, where hyphenated compounds stay whole ("card-not-present" is a
        # channel, not a negation); only then are positions mapped onto the normalized words.
        raw = re.findall(r"[a-z0-9'’]+(?:-[a-z0-9'’]+)*", question.lower())
        if any("-" in r for r in raw):
            qwords_for_neg = []
            for r in raw:
                qwords_for_neg.extend(["#"] * len(_words(r)) if "-" in r else _words(r))
        else:
            qwords_for_neg = qwords
        for neg in _NEGATORS:
            n = neg.split()
            for i in range(len(qwords) - len(n) + 1):
                if qwords_for_neg[i:i + len(n)] == n:
                    j = i + len(n)
                    if j < len(qwords) and qwords[j] in ("a", "an", "the", "for", "on"):
                        j += 1
                    skip.update(range(j, min(j + 2, len(qwords))))
        for idx, w0 in enumerate(qwords):
            if idx in skip:
                continue
            exp = self.abbreviations.get(w0, w0).split()
            if all(x in GENERIC for x in exp) or all(_stem(x) in known for x in exp):
                continue
            w = w0
            if w in GENERIC or w.isdigit() or re.fullmatch(r"\d+(st|nd|rd|th|k|m)?", w):
                continue
            s = _stem(w)
            if s in known or w in acr:
                continue
            if len(w) >= 5 and any(_one_edit(w, k) or _one_edit(s, k) for k in known if len(k) >= 4):
                continue            # one-letter typo of a word the passage uses
            out.append(w)
        return list(dict.fromkeys(out))

    # -- combined ---------------------------------------------------------------------------------------------
    def check(self, question: str, passage_id: str, passage_text: str, title: str = "") -> dict:
        """{'applies': bool, 'reason': str, ...}. Deterministic; no model."""
        entry = self.passages.get(passage_id)
        if entry is None:
            return {"applies": False, "reason": "no_scope_metadata"}
        if entry.get("text_sha256") != hashlib.sha256(passage_text.encode("utf-8")).hexdigest():
            return {"applies": False, "reason": "scope_metadata_stale"}
        conflicts = self.veto(question, entry.get("constraints", []))
        if conflicts:
            return {"applies": False, "reason": "names_other_scope_value", "conflicts": conflicts}
        words = self.unexplained(question, passage_id, passage_text, title)
        if not words:
            return {"applies": True, "reason": "all_words_accounted_for"}
        return {"applies": False, "reason": "unaccounted_words", "unaccounted": words}
