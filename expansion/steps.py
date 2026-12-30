"""Reading a crash alert or error against a job's steps. Shared by the two step apps (AG01, AG02).

Positive shapes only. Every sentence of the alert must be one of a few exact shapes, or a person reads it:

  NOT    "No funds had been reserved yet."  "Nothing was posted."   (No/Nothing, at most two step nouns, had/has/was been + a done verb)
  REFUSED "CLOSE-2291: booking service rejected the loan (code 409, rate lock expired)."
  CRASH  "payments-worker-3 was OOM-killed at 14:02:11 while preparing the $15,000 hold."  "Host reboot at 09:41."
  EARLIER "Escrow hold of $4,100,000 is in place."   (only for a step before the one that failed)
  DONE   the quote itself, one whole sentence, when the effect had happened.

A modifier the shapes do not know ("No wire retry", "No second notice"), a verb such as polling or confirming, a claim about
a claim ("the dashboard wrongly claims that..."), or any other sentence, in whatever words, goes to a person. The quote is always
read as the whole sentences it touches.
"""
import re

MODAL = r"\b(may|might|could|would|possibly|perhaps|probably|whether|unclear|unknown|or|started|began|tried|attempt\w*|wrongly|claims?|says?|shows?|reports?|appears?|seems?|untrue|false)\b"
TIME = r"\d{1,2}:\d{2}(?::\d{2})?"
SUBJECT = r"(?:the |a )?(?:[a-z]+[- ])?(?:worker|host|job|process|pod)(?:-\d+)?"  # the job itself; never a service or the network
CRASHED = r"(?:was )?(?:oom-killed|killed(?: by signal \d+)?|died|crashed|rebooted|stopped|timed out|raised an error)"  # never "restarted": a run after a restart is a new story
CLAUSE = r"(?:the )?(?:[a-z]+'s |[a-z]+ )?(?:worker|job|reply|host) (?:died|crashed|timed out|raised an error)(?: before it could record the send)?"  # no free text


def sentences(text):
    return [t.strip() for t in re.split(r"(?<=[.!?])\s+", text.strip()) if t.strip()]


def names(t, words):
    return any(re.search(r"\b" + w, t.lower()) for w in words)


def _phrase(nouns):
    return r"(?:the )?(?:\$[\d,]+(?:\.\d\d)? )?(?:%s)(?: (?:%s))?(?: step)?" % ("|".join(nouns), "|".join(nouns))


def plain_not(t, done, nouns):
    """NOT or REFUSED, exactly."""
    n = "|".join(nouns)
    if re.fullmatch(r"(?:no|nothing)(?: (?:%s)){0,2} (?:had|has|have|was|were) (?:yet )?(?:been )?%s(?: yet)?\." % (n, done), t, re.I):
        return True
    return bool(re.fullmatch(r"(?:[A-Z][A-Z0-9]*-\d+: )?(?:the )?(?:booking|payment|mail|core) (?:service|system) (?:rejected|refused) the (?:%s)(?: \(code \d+(?:, (?:rate lock expired|missing document|validation failed))?\))?\." % n, t, re.I))


def crash(t, nouns):
    """CRASH, exactly: who died and when, and at most 'while preparing/starting' a step."""
    return bool(re.fullmatch(r"(?:%s:? )?(?:%s %s|host reboot)(?: at %s)?(?: (?:while|during) (?:preparing|starting) %s| during %s)?\." % (TIME, SUBJECT, CRASHED, TIME, _phrase(nouns), _phrase(nouns)), t, re.I))


def earlier_done(t, nouns, done):
    """EARLIER, exactly: 'Escrow hold of $4,100,000 is in place.'"""
    return bool(re.fullmatch(r"(?:the )?(?:%s)(?: (?:%s))?(?: of \$[\d,]+(?:\.\d\d)?)? (?:is|was|has been|had been) %s\." % ("|".join(nouns), "|".join(nouns), done), t, re.I))


def whole(quote, text):
    """The whole sentences of the text that the quote touches, so a part of a sentence is always read with the rest of it."""
    q = quote.strip().rstrip(".,;")
    at = text.find(q) if q else -1
    if at < 0:
        return ""
    out, pos = [], 0
    for t in sentences(text):
        start = text.find(t, pos); pos = start + len(t)
        if start < at + len(q) and at < pos:
            out.append(t)
    return " ".join(out)


def effect_said(quote, words, happened, done, not_yet, nouns=None, text=""):
    q = whole(quote, text) if text else quote.strip()
    if not q:
        return False
    if happened:
        clauses = [c.strip(" .") for c in re.split(r"(?<!\d),|,(?!\d)|;|:(?!\d)|\b(?:then|but|and)\b", q.lower()) if c.strip(" .")]
        parts = [c for c in clauses if names(c, words)]
        return len(sentences(q)) == 1 and bool(parts) and any(re.search(done, p) for p in parts) and not any(re.search(MODAL, p, re.I) for p in parts) \
            and not any(re.search(not_yet, p) for p in parts) and all(c in parts or re.fullmatch(CLAUSE, c) for c in clauses)
    said = sentences(q)
    return any(names(t, words) and plain_not(t, done, nouns) for t in said) and all(plain_not(t, done, nouns) or crash(t, nouns) for t in said)


def against(text, quote, step, happened, steps, words, done, nouns, not_done=None):
    """Every sentence outside the quote must be one of the shapes, and none may say a later step happened. At most one
    sentence is the crash, and a crash that names a step must name this one."""
    q, earlier, later = sentences(whole(quote, text)), steps[:steps.index(step)], steps[steps.index(step) + 1:]
    every = sorted({w for s in steps for w in nouns[s]}, key=len, reverse=True)
    not_done = not_done or {s: done for s in steps}
    out, crashes = [], 0
    for t in sentences(text):
        if crash(t, every):
            crashes += 1
            other = [s for s in steps if s != step and (names(t, words[s]) or re.search(r"\b(?:%s)\b" % "|".join(set(nouns[s]) - set(nouns[step]) or ["@"]), t, re.I))]
            if other:  # the crash names another step, by its words or by any of its nouns ('during the payment')
                out.append(t)
            continue
        if t in q:
            if any(names(t, words[s]) for s in later):
                out.append(t)
            continue
        ok = any(plain_not(t, not_done[s], nouns[s]) for s in steps) and not (happened and names(t, words[step])) \
            or any(earlier_done(t, nouns[s], not_done[s]) for s in earlier)  # an earlier step, with its own verb only
        if not ok:
            out.append(t)
    return out + (["%d crash sentences, not one" % crashes] if crashes > 1 else [])
