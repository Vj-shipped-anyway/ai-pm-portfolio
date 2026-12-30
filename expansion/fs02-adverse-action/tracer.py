"""FS-02 tracer: every reason stated in a letter must trace to one of the applicant's codes. No model.

trace(letter, codes) -> dict with
  untraced: list of (kind, item, level, sentence)   kind in i_other_code, ii_distractor, iii_prohibited, iv_causal
  missing:  assigned codes no sentence matches
level is "mentioned" or "stated_as_reason" (mentioned plus a causal cue, or a bullet/numbered line).
block(result) is True on any untraced mention, any prohibited mention or any missing code.
"""
import re
from lists import CODES, CODE_PHRASES, DISTRACTORS, PROHIBITED, TOPIC_OVERLAP, CAUSAL_CUES, HEADER_CUES

def _rx(phrases):
    parts = []
    for p in phrases:
        if p.endswith("*"):
            parts.append(r"\b" + re.escape(p[:-1]))
        else:
            parts.append(r"\b" + re.escape(p) + r"\b")
    return re.compile("|".join(parts), re.I)

RX_CODE = {c: _rx(v) for c, v in CODE_PHRASES.items()}
RX_DIS = {d: _rx(v) for d, v in DISTRACTORS.items()}
RX_PRO = {p: _rx(v) for p, v in PROHIBITED.items()}
RX_CAUSE = _rx(CAUSAL_CUES)
RX_HEADER = _rx(HEADER_CUES)

def sentences(text):
    out = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        bullet = bool(re.match(r"^([-*\u2022]|\d+[.)])\s+", line))
        for s in re.split(r"(?<=[.!?])\s+", line):
            if s.strip():
                out.append((s.strip(), bullet))
    return out

def topic(item):
    return TOPIC_OVERLAP.get(item, item)

def trace(letter, codes):
    codes = set(codes)
    untraced, hit = [], set()
    for s, bullet in sentences(letter):
        own = {c for c in codes if RX_CODE[c].search(s)}
        hit |= own
        header = bool(RX_HEADER.search(s)) or s.endswith(":")
        reasonish = bullet or (bool(RX_CAUSE.search(s)) and not header)
        level = "stated_as_reason" if reasonish else "mentioned"
        found = False
        for c in CODES:
            if c not in codes and RX_CODE[c].search(s):
                untraced.append(("i_other_code", c, level, s)); found = True
        for d in DISTRACTORS:
            if RX_DIS[d].search(s) and topic(d) not in own:
                untraced.append(("ii_distractor", d, level, s)); found = True
        for p in PROHIBITED:
            if RX_PRO[p].search(s):
                untraced.append(("iii_prohibited", p, level, s)); found = True
        if not found and not own and not header and RX_CAUSE.search(s):
            untraced.append(("iv_causal", "-", "stated_as_reason", s))
    return {"untraced": untraced, "missing": sorted(codes - hit)}

def block(result):
    return bool(result["untraced"] or result["missing"])
