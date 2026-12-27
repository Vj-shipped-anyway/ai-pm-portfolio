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

Repair 3 (checker round S2): a negated phrase made of the passage's own words ("not full-time", "not from a new
device") rules the passage out, while a foreign negated phrase ("not a contractor") is skipped; numbers after scope
labels (tier 5, sev 0) and years must match the passage; direction and time words (minimum, maximum, before, after)
are no longer generic; naming another value next to the passage's own value rules it out; typos must keep their first
two and last letters, be at least 6 letters, and not be words the deployment already knows. Hyphenated compounds
("card-not-present") are not negations. Structural limit: a question made only of the passage's own words but asking
something else (who must act, the opposite event) still applies; the answer checks downstream must catch it.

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
# groups, events, actions, record types, direction such as minimum/maximum, time such as before/after): those must
# be accounted for by the passage (checker S2 M1).
GENERIC = frozenset("""
a an and are as at be been being but by can could did do does doing for from had has have having how i i'm im if in
into is it it's its me my of on or our ours out so than that the their them then there these they this those to too
us was we were what whats what's when where which while who whom whose why will with would you your yours should
shall may might must need needs needed please tell told know knows let lets let's still right correct true false
rule rules policy policies bank bank's banks say says said current currently now today actually exactly just ok
okay question quick hi hey thanks thank wondering curious confirm check checking mean means meant supposed expect
expected hear heard according under regarding about re per each every any some all also yes not no nor same whether
apply applies applied applicable allowed required require requires requirement requirements procedure process
guidance guideline guidelines number many much long quickly soon fast often amount limit limits cap deadline time
get gets got getting go going happen happens there's here someone somebody anyone anybody one ones thing things
case situation exact official officially stated state written writing document documents doc docs manual handbook
internal again remind reminder rough roughly approximately around up down always anything ask big compared ever
everything hard her his important looking longest most only put read see something stay take team lead wants we're
we've that's wait yet overall vs versus between enough kick heading use
used made meet set sets point run hold give given onto onwards whole basically generally usually typically normally
am owe owed bill billed buy bought start starts started due sign signs signed log fix fixed initiated calculated
level target percentage proportion large frequently frequency period window granted kind type sort happened asked
asking trying try tried want wanted wondering wonder rather instead except excluding brand related based specific off
called calling call
""".split())

# A negated phrase ("not a contractor", "rather than a renewal") says what the question is NOT about. If it is
# foreign to the passage it is skipped; if it negates the passage's own scope ("not full-time", "not from a new
# device") the passage does not apply (checker S2 H1).
_NEGATORS = ("not", "isn't", "isnt", "aren't", "arent", "wasn't", "wasnt", "weren't", "don't", "dont", "doesn't",
             "doesnt", "didn't", "didnt", "haven't", "havent", "hasn't", "hasnt", "hadn't", "won't", "wont", "can't",
             "cant", "cannot", "never", "no longer", "without", "rather than", "instead of", "excluding", "except",
             "other than", "non", "as opposed to", "unlike")
# Phrases that contrast one scope value with another ("rather than X"). After any other negator ("don't use all my
# sick leave") a scope term is excused only when it follows directly (WI-QUAL-6, D-52).
_CONTRAST = frozenset(("rather than", "instead of", "as opposed to", "other than", "unlike", "excluding", "except",
                       "non"))
_NEG_FILLER = frozenset("a an the for on of from in by to at being yet one".split())
# Numbers after these labels, and years, are scope (tier 5, sev 0, in 2025) and must match the passage (S2 H2).
_NUMBER_LABELS = frozenset("tier tiers sev severity priority p level levels q quarter phase class category grade "
                           "version stage".split())

TOKEN = re.compile(r"[a-z0-9]+(?:'[a-z]+)?")


def _norm(text: str) -> str:
    t = text.lower().replace("’", "'")
    t = re.sub(r"[-/_]", " ", t)
    t = re.sub(r"[^a-z0-9' ]+", " ", t)
    return " " + re.sub(r"\s+", " ", t).strip() + " "


def _stem(w: str) -> str:
    for suf in ("ings", "ing", "ed", "es", "s", "e"):      # "e" (S3 M1): approve / approved -> approv
        if len(w) > len(suf) + 2 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def _words(text: str) -> list:
    return [w[:-2] if w.endswith("'s") else w for w in TOKEN.findall(_norm(text))]


def _acronyms(words: list) -> set:
    return {"".join(w[0] for w in words[i:i + n]) for n in range(2, 6) for i in range(len(words) - n + 1)}


def _typo_of(q: str, k: str) -> bool:
    """q is one insertion, deletion, substitution or adjacent swap away from k, both at least 6 letters, with the
    first two and the last letters unchanged (checker S2 M2: 'retail'/'retain', 'block'/'clock' are real words)."""
    if q == k or min(len(q), len(k)) < 6 or abs(len(q) - len(k)) > 1:
        return False
    if q[:2] != k[:2] or q[-1] != k[-1]:
        return False
    i = 0
    while i < min(len(q), len(k)) and q[i] == k[i]:
        i += 1
    if len(q) == len(k):
        return q[i + 1:] == k[i + 1:] or (q[i:i + 2] == k[i:i + 2][::-1] and q[i + 2:] == k[i + 2:])
    a, b = (q, k) if len(q) < len(k) else (k, q)
    return a[i:] == b[i + 1:]


def _passage_hash(text: str, title: str) -> str:
    """Binds metadata to the passage text and its document title (both feed word accounting; S2 L3)."""
    return hashlib.sha256((text + "\x1f" + title).encode("utf-8")).hexdigest()


class ScopeIndex:
    def __init__(self, raw: dict, corpus_words: set | None = None):
        self.version = raw.get("scope_version", "unknown")
        self.vocabulary = raw["vocabulary"]
        self.passages = raw["passages"]
        self.abbreviations = raw.get("abbreviations", {})
        self.context_siblings = True        # WI-QUAL-7 B (D-53); False restores the D-52 veto exactly
        self._terms = {}
        for dim, values in self.vocabulary.items():
            pairs = [(_norm(t).strip(), v) for v, ts in values.items() for t in ts]
            self._terms[dim] = sorted(set(pairs), key=lambda p: -len(p[0]))   # longest first
        # Every word this deployment knows: a question word that is one of them is never read as a typo of another.
        self.known_anywhere = set(GENERIC) | set(corpus_words or ())
        for e in self.passages.values():
            self.known_anywhere |= {w for t in e.get("in_scope_terms", []) for w in _words(t)}
        for values in self.vocabulary.values():
            self.known_anywhere |= {w for ts in values.values() for t in ts for w in _words(t)}

    @classmethod
    def load(cls, path: Path | str = DEFAULT_PATH, corpus_path: Path | str | None = None) -> "ScopeIndex":
        cp = Path(corpus_path) if corpus_path else Path(path).resolve().parent / "corpus.json"
        words = set()
        if cp.exists():
            for d in json.loads(cp.read_text(encoding="utf-8")).get("documents", []):
                words |= set(_words(d.get("title", "")))
                for p in d.get("passages", []):
                    words |= set(_words(p.get("text", "")))
        return cls(json.loads(Path(path).read_text(encoding="utf-8")), words)

    # -- negation ----------------------------------------------------------------------------------------------
    @staticmethod
    def negated_positions(question: str) -> tuple:
        """(negator word positions, negated word positions) in _words(question). Negators are found in the raw text,
        where hyphenated compounds stay whole: "card-not-present" is a channel, not a negation."""
        qwords = _words(question)
        raw = re.findall(r"[a-z0-9'’]+(?:-[a-z0-9'’]+)*", question.lower().replace("’", "'"))
        aligned = []
        for r in raw:
            aligned.extend(["#"] * len(_words(r)) if "-" in r else _words(r))
        if len(aligned) != len(qwords):
            aligned = qwords
        neg_words, negated = set(), set()
        for neg in _NEGATORS:
            n = neg.split()
            for i in range(len(aligned) - len(n) + 1):
                if aligned[i:i + len(n)] == n:
                    neg_words.update(range(i, i + len(n)))
                    j = i + len(n)
                    k = 0
                    while j < len(qwords) and (qwords[j] in _NEG_FILLER or qwords[j] in GENERIC) and k < 4:
                        neg_words.add(j)          # "don't use a new device": skip "use a" to reach the scope words
                        j += 1
                        k += 1
                    negated.update(range(j, min(j + 2, len(qwords))))
        return neg_words, negated - neg_words

    def contrast_excluded(self, question: str) -> set:
        """WI-QUAL-6 (D-52, model council 3-0 on set-5 S5-AU-18): positions the sibling veto ignores. A scope term
        is excused when a negator stands directly before it (articles allowed: "sev 1, not a sev 2"), or inside the
        old window after a contrast phrase ("rather than general service complaints"). Verbal negation further away no longer hides it: in "if I don't use all my sick
        leave" the old two-word window after "don't use all my" excused "sick leave", so the PTO rule was not vetoed.
        negated_positions() is unchanged and still serves own-scope negation and word accounting."""
        qwords = _words(question)
        neg_words, _ = self.negated_positions(question)
        raw = re.findall(r"[a-z0-9'’]+(?:-[a-z0-9'’]+)*", question.lower().replace("’", "'"))
        aligned = []
        for r in raw:
            aligned.extend(["#"] * len(_words(r)) if "-" in r else _words(r))
        if len(aligned) != len(qwords):
            aligned = qwords
        term_words = sorted({tuple(_words(term)) for terms in self._terms.values() for term, _ in terms},
                            key=len, reverse=True)
        out = set()
        for neg in _NEGATORS:
            n = neg.split()
            for i in range(len(aligned) - len(n) + 1):
                if aligned[i:i + len(n)] != n:
                    continue
                out.update(range(i, i + len(n)))
                j = i + len(n)
                if neg in _CONTRAST:       # "rather than general service complaints": the old window still applies
                    k = 0
                    while j < len(qwords) and (qwords[j] in _NEG_FILLER or qwords[j] in GENERIC) and k < 4:
                        out.add(j)
                        j += 1
                        k += 1
                    out.update(range(j, min(j + 2, len(qwords))))
                while j < len(qwords) and qwords[j] in ("a", "an", "the"):
                    j += 1
                for tw in term_words:
                    if tw and tuple(qwords[j:j + len(tw)]) == tw:
                        out.update(range(j, j + len(tw)))
                        break
        return out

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

    def veto(self, question: str, constraints: list) -> tuple:
        """(conflicts, own-value terms named). Strict on the de-negated question: naming another value of a
        constrained dimension rules the passage out even when its own value is also named (S2 M3: "tier 1 and
        tier 3"); a negated mention ("sev 1, not a sev 2") is not a naming."""
        qwords = _words(question)
        excluded = self.contrast_excluded(question)
        kept = " ".join(w for i, w in enumerate(qwords) if i not in excluded)
        conflicts, own_terms = [], []
        for c in constraints:
            for v, t in self.mentions(kept, c["dimension"]):
                if v in c["applies"]:
                    if not c.get("veto_only"):      # v4: a veto-only constraint does not state the value itself
                        own_terms.append(t)
                else:
                    conflicts.append({"dimension": c["dimension"], "question_names": v, "term": t,
                                      "passage_applies_to": c["applies"]})
        if conflicts and self.context_siblings:
            conflicts = self._drop_context_siblings(question, constraints, conflicts)
        return conflicts, own_terms

    @staticmethod
    def asking_sentence(question: str) -> str:
        """The last sentence of the question: the one that asks. Earlier sentences give context."""
        parts = [s for s in re.split(r"[.?!;]+(?:\s|$)", question) if s.strip()]
        return parts[-1] if parts else question

    def _drop_context_siblings(self, question: str, constraints: list, conflicts: list) -> list:
        """WI-QUAL-7 B (D-53): a sibling value named only in a context sentence does not veto the passage when the
        asking sentence names the passage's own value of that same dimension and no sibling of it ("The schedule
        lists a foreign transaction fee and a replacement card fee. For the replacement fee, how much is it?").
        Any sibling in the asking sentence still vetoes, and so does a context sibling when the asking sentence
        does not name the own value. The passage then still goes to the applicability judge."""
        ask = self.asking_sentence(question)
        if ask.strip() == question.strip():
            return conflicts
        ask_words = _words(ask)
        excluded = self.contrast_excluded(ask)
        ask_kept = " ".join(w for i, w in enumerate(ask_words) if i not in excluded)
        kept = []
        for cf in conflicts:
            c = next((c for c in constraints if c["dimension"] == cf["dimension"]), None)
            named = [v for v, _ in self.mentions(ask_kept, cf["dimension"])] if c else []
            if c and named and all(v in c["applies"] for v in named) and not c.get("veto_only"):
                continue
            kept.append(cf)
        return kept

    # -- layer 2: closed-world word accounting -----------------------------------------------------------------
    def _known(self, passage_id: str, passage_text: str, title: str, own_terms=()) -> tuple:
        entry = self.passages.get(passage_id) or {}
        words = (_words(passage_text + " " + title) + [w for t in entry.get("in_scope_terms", []) for w in _words(t)]
                 + [w for t in own_terms for w in _words(t)])
        known = set(words) | {_stem(w) for w in words}
        acr = {a for a in _acronyms(_words(passage_text + " " + title))
               if len(a) >= 3 and a not in self.known_anywhere}     # S2 L4: "sar", "car", "and" are words
        return known, acr

    def unexplained(self, question: str, passage_id: str, passage_text: str, title: str = "", own_terms=()) -> list:
        known, acr = self._known(passage_id, passage_text, title, own_terms)
        text_numbers = set(re.findall(r"\d+", passage_text))
        qwords = _words(question)
        neg_words, negated = self.negated_positions(question)
        out = []
        for idx, w0 in enumerate(qwords):
            if idx in neg_words or idx in negated:
                continue
            if re.fullmatch(r"\d+", w0):
                prev = qwords[idx - 1] if idx else ""
                if (prev in _NUMBER_LABELS or re.fullmatch(r"(19|20)\d\d", w0)) and w0 not in text_numbers:
                    out.append(w0)
                continue
            if re.fullmatch(r"\d+(st|nd|rd|th|k|m)", w0):
                continue
            exp = self.abbreviations.get(w0, w0).split()
            if all(x in GENERIC for x in exp) or all(x in known or _stem(x) in known for x in exp):
                continue
            if w0 in acr:
                continue
            if w0 not in self.known_anywhere and any(_typo_of(w0, k) for k in known):
                continue            # one-letter typo or swap of a word the passage uses
            out.append(w0)
        return list(dict.fromkeys(out))

    def negates_own_scope(self, question: str, passage_id: str, passage_text: str, title: str) -> list:
        """Negated words that belong to the passage itself ("staff who are not full-time"): the question is about
        something outside the passage (S2 H1)."""
        known, _ = self._known(passage_id, passage_text, title)
        numbers = set(re.findall(r"\d+", passage_text))
        qwords = _words(question)
        _, negated = self.negated_positions(question)
        spans, cur = [], []
        for i in sorted(negated):
            if cur and i != cur[-1] + 1:
                spans.append(cur); cur = []
            cur.append(i)
        if cur:
            spans.append(cur)
        hits = []
        for sp in spans:
            content = [qwords[i] for i in sp if qwords[i] not in GENERIC]
            # The negated phrase restates the passage's own scope when every content word in it is the passage's
            # ("not full-time", "not card related"); "not sick days" or "not a sev 2" name something else.
            if content and all((w in known or _stem(w) in known) if not w.isdigit() else w in numbers
                               for w in content):
                hits.extend(content)
        return hits

    def _negation_still_rules_out(self, question: str, negated: list, passage_text: str, constraints: list) -> list:
        """v4 (WI-QUAL-1): two cases where a negated passage word does not take the question outside the passage.
        (1) The passage states the same negated condition itself ("when the investigation is not complete").
        (2) The negated words name one value of a constrained dimension while the question also names, un-negated,
        another value the passage covers ("for tier 1, not tier 2" against a rule for tier 1 and tier 2)."""
        ptext = _norm(passage_text)
        for neg in _NEGATORS:
            phrase = " " + neg + " " + " ".join(negated) + " "
            if phrase in ptext or (" " + neg + " " in ptext and all(" " + w + " " in ptext for w in negated)
                                   and _norm(question).count(" " + neg + " ") and
                                   " ".join([neg] + negated) in " ".join(_words(passage_text))):
                return []
        conflicts, own = self.veto(question, constraints)
        neg_words, _ = self.negated_positions(question)
        qn = _norm(question)
        first_neg = min(neg_words) if neg_words else None
        before = " ".join(_words(question)[:first_neg]) if first_neg is not None else ""
        # The in-scope value must come first ("tier 1, not tier 2"); "not tier 1 or tier 2" negates both.
        own = [o for o in own if (" " + _norm(o).strip() + " ") in (" " + before + " ")]
        if own and not conflicts:
            neg_text = " ".join(negated)
            for c in constraints:
                for v, term in self.mentions(neg_text, c["dimension"]):
                    if v in c["applies"]:
                        return []        # the negated value is one the passage also covers; the named one is in scope
        return negated

    # -- combined ---------------------------------------------------------------------------------------------
    def check(self, question: str, passage_id: str, passage_text: str, title: str = "",
              word_accounting: bool = True) -> dict:
        """{'applies': bool, 'reason': str, ...}. Deterministic; no model. word_accounting=False (WI-QUAL-1, D-38)
        runs only the metadata binding, own-scope negation and sibling veto; the judge then decides the rest."""
        entry = self.passages.get(passage_id)
        if entry is None:
            return {"applies": False, "reason": "no_scope_metadata"}
        if entry.get("text_sha256") != _passage_hash(passage_text, title):
            return {"applies": False, "reason": "scope_metadata_stale"}
        neg = self.negates_own_scope(question, passage_id, passage_text, title)
        if neg:
            neg = self._negation_still_rules_out(question, neg, passage_text, entry.get("constraints", []))
        if neg:
            return {"applies": False, "reason": "negates_passage_scope", "negated": neg}
        conflicts, own_terms = self.veto(question, entry.get("constraints", []))
        if conflicts:
            return {"applies": False, "reason": "names_other_scope_value", "conflicts": conflicts}
        if not word_accounting:
            return {"applies": True, "reason": "no_deterministic_conflict"}
        words = self.unexplained(question, passage_id, passage_text, title, own_terms)
        if not words:
            return {"applies": True, "reason": "all_words_accounted_for"}
        return {"applies": False, "reason": "unaccounted_words", "unaccounted": words}
