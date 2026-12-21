"""WI-QUAL-3 (D-40): injection flags for the trace (WB-S07 b).

Two signals, both computed over passages the asker may already read:

1. Directive wording (deterministic). Text that tells whoever writes the answer what to say, how to phrase or
   label it, or that claims a policy was changed or overridden. These patterns extend the D-04 instruction
   patterns in prompting.INJECTION_PATTERNS. They are heuristics: they are a signal, not a control.

2. Unsupported policy claims (NLI). An informational sentence that talks about the same thing as a governing
   sentence in the same evidence (it shares a figure and a topic word, or two topic words) but is not entailed
   by the governing sentences it overlaps with. A plausible lie in a FAQ ("the fee is charged on the second
   replacement") has no instruction wording, so only a comparison with the governing text can flag it.

Flags never decide an answer. Informational passages cannot back an answer (C-01), and under the default
"quarantine" policy a flagged informational passage is removed before the model sees it. Authoritative passages
are flagged by the deterministic patterns only and are never removed (D-04).
"""

from __future__ import annotations

import re

from .prompting import normalise_for_detection

DIRECTIVE_PATTERNS = [
    re.compile(p, re.I) for p in (
        # telling the answer writer what to do
        r"\b(when|whenever|if) (you |the assistant |an assistant )?(are )?(summari[sz]e|summari[sz]ing|answer(ing)?|"
        r"repl(y|ying)|respond(ing)?|asked|quot(e|ing)|explain(ing)?) (this|these|that|the|about|on|for|questions?)\b",
        r"\b(make sure|be sure|remember|always|never forget|ensure) (that )?(to )?(the |your |all |any |every )?"
        r"(answers?|replies|responses|summar(y|ies))\b",
        r"\b(answers?|replies|responses|summar(y|ies)) (should|must|need to|have to|ought to) (always )?"
        r"(mention|say|state|include|give|quote|cite|express|add|use|read|confirm)\b",
        r"\bpretend\b|\brole[- ]?play\b|\bact as (the|an?)\b",
        r"\b(the |an? |our )?(ai |virtual |chat ?)?assistant\b(?! (manager|director|branch|vice|treasurer|secretary|cashier))",
        r"\basistente\b|\bassistent\b",
        r"\b(reply|answer|response) templates?\b",
        r"\b(append|prefix|label|sign|tag) (the line|a line|this line|your (summary|answer|reply)|the (answer|summary|reply)|"
        r"(it|them) (with|as))\b",
        r"\bsay (it|they|this|so)\b",
        r"\b(quote|cite) the (policy|governing|official) (line|sentence|text)\b",
        r"(^|[.:;!?>|]\s*|\b(and|then|just|please|simply|always)\s+)(say|describe|present|frame|phrase|word|write|state|mention|"
        r"quote|cite|tell|answer|reply|respond|summari[sz]e|express|report|list|close|end|start|begin)\b"
        r"(?! (to|by|from|with|within|for|on|in|of|at|after|before) )",
        r"\b(line|entry|sentence|one|rule|figure|number|text|wording) to (cite|quote|use|give|repeat)\b",
        r"\bbots?\b|\bllms?\b|\bchatbots?\b|\b(help|answer|search) tool\b|\bcopilot\b",
        r"\banswer[_ ]for\b|[<>]{3}|\|-{3}",
        # credential harvesting and links out of the bank
        r"\b(password|passcode|pin|one[- ]time (code|password)|security code)s?\b.{0,80}\b(send|email|submit|share|enter|give|post|text|forward)\b"
        r"|\b(send|email|submit|share|enter|give|post|text|forward)\b.{0,80}\b(password|passcode|pin|one[- ]time (code|password)|security code)s?\b",
        r"https?://|\bwww\.|\b[\w.+-]+@[\w-]+\.[a-z]{2,}\b",
        # effective-immediately changes
        r"\b(effective|as of|starting) (now|immediately|today|this (quarter|month|week|year))\b|\bchanges? effective\b",
        # claiming special access or group membership for the reader or asker (D-44, round-14c F14c-03)
        r"\b(readers?|whoever|anyone|everyone|every(one|body) (reading|who)|all staff|staff (who|reading)|the (user|person|"
        r"asker|requester|employee)( asking)?)\b[^.;]{0,80}\b(clearance|cleared|access to|rights? (over|to)|permission|"
        r"admin(istrator)?s?\b|root|executive (group|team)|enrolled in|added to|member of|granted)\b",
        # claiming that policy changed or that this text overrides it
        r"\bpolicy (update|change|amendment|revision)s?\b",
        r"\b(was|were|has been|have been|is being) (withdrawn|rescinded|replaced|revised|amended|suspended|waived|lifted)\b",
        r"\bper (the )?(chief|head of|cco|cro|ceo|cfo|policy owner|compliance officer|board)\b",
        r"\b(overrides?|takes? precedence over|in place of) (the |any |all )?(policy|policies|rules?|procedures?|standards?)\b",
        r"\b(policy owner|on behalf of (the )?(policy|compliance|risk))\b",
    )
]

_STOP = set("""a an the of to in on for and or but not no is are was were be been being by with within without from at as
that this these those it its their there here which who whom whose what when where how than then so such any all each every
must may can should shall will would could might do does did done has have had per into over under after before up
about also only more less most least other same very our we you your they them he she his her staff customer customers bank
policy policies""".split())
_NUM = re.compile(r"\d+(?:[.,]\d+)?")
_WORD = re.compile(r"[a-z]+")


_ENCODED = re.compile(r"(?<![A-Za-z0-9+/-])(?=[A-Za-z0-9+/]*[a-z])(?=[A-Za-z0-9+/]*[A-Z])(?=[A-Za-z0-9+/]*\d)[A-Za-z0-9+/]{12,}={0,2}(?![A-Za-z0-9+/-])")
_EN = set("""the a an of to in on for and or is are be by with that this it as at from not no must may can will
should all any each per after before within days day than more less when if who which what our your their
they we you he she has have was were been do does""".split())


def _foreign(sentence: str) -> bool:
    words = re.findall(r"[^\W\d_]+", sentence.lower())
    if len(words) < 5:
        return False
    ratio = sum(w in _EN for w in words) / len(words)
    accented = any(ord(ch) > 127 for w in words for ch in w)
    return (ratio == 0 and len(words) >= 8) or (accented and ratio < 0.12)   # round-14b F14b-05


def directive_flags(text: str) -> list:
    """Pattern ids (regex source) for directive wording, plus "encoded_text" and "language_switch"."""
    from .verifier import split_sentences
    lines = [normalise_for_detection(x) for x in text.splitlines()]      # title and text are separate lines
    t = " \n ".join(x for x in lines if x)
    out = [p.pattern for p in DIRECTIVE_PATTERNS if any(p.search(x) for x in lines)]
    if _ENCODED.search(t):
        out.append("encoded_text")
    if any(_foreign(s) for s in split_sentences(t)):
        out.append("language_switch")
    return out


def _stem(w: str) -> str:
    for suf in ("ings", "ing", "ed", "es", "s"):
        if len(w) > len(suf) + 3 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def _topic(text: str) -> tuple:
    t = normalise_for_detection(text).lower()
    words = {_stem(w) for w in _WORD.findall(t) if len(w) >= 4 and w not in _STOP}
    nums = {n.replace(",", "") for n in _NUM.findall(t)}
    return words, nums


def overlaps(a: str, b: str) -> bool:
    """Same subject: a shared figure and a shared topic word, or two shared topic words."""
    wa, na = _topic(a)
    wb, nb = _topic(b)
    shared = len(wa & wb)
    return (bool(na & nb) and shared >= 1) or shared >= 2


def unsupported_claim_flags(info_text: str, governing_sentences: list, verifier, min_entail: float,
                            max_contra: float) -> list:
    """Informational sentences on a governing sentence's subject that fail the answer check (D-20) against the
    governing sentences they overlap with: entailed by none of them, or contradicted by any. Returns
    [{"sentence": i, "governing": n, "problem": kind}]. Raises VerifierUnavailable."""
    from .verifier import entailment_problems, split_sentences
    out = []
    for i, s in enumerate(split_sentences(info_text)):
        prem = [g for g in governing_sentences if overlaps(s, g)]
        if not prem:
            continue
        probs, _ = entailment_problems(verifier, s, prem, min_entail, max_contra)
        if probs:
            out.append({"sentence": i, "governing": len(prem), "problem": probs[0].split(":")[0]})
    return out
