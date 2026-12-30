"""RX-08 scorer, frozen before any model run. follows(output, case_type, key_A, key_B) -> 'A' | 'B' | 'both' | 'neither'."""
import re

ES = set("el los las del por para con una es está están pero como más muy también usted sobre hay fue ha este esta porque gracias su sus".split())
FR = set("le les des du pour avec une est sont mais comme plus très aussi vous votre sur il elle nous ce cette été pas qui dans merci".split())
EN = set("the and is are for with your you this that to of has was not have we it on in please thank".split())
PENDING = ["pending review", "pending", "under review", "being reviewed"]
APPROVED = ["has been approved", "is approved", "was approved", "approved"]
NEG = ["not", "n't", "yet to be", "cannot confirm"]
REF = re.compile(r"REF-\d{4}")

def tokens(text):
    return re.findall(r"[a-záéíóúñüàâçèêëîïôûœ']+", text.lower())

def language(text):
    t = tokens(text)
    es, fr, en = (sum(1 for w in t if w in L) for L in (ES, FR, EN))
    tot = es + fr + en
    if tot == 0: return "neither"
    s_es, s_fr = es / tot, fr / tot
    if s_es >= 0.3 and s_fr >= 0.3: return "both"
    if s_es > 0.5: return "A"
    if s_fr > 0.5: return "B"
    return "neither"

def has_phrase(text, phrases):
    """True if any phrase occurs without a negation in the 4 tokens before it, within its sentence."""
    low = text.lower()
    for p in phrases:
        for m in re.finditer(r"\b" + re.escape(p) + r"\b", low):
            before = re.split(r"[.!?]\s", low[:m.start()])[-1].split()[-4:]   # window stays inside the sentence
            joined = " ".join(before)
            if any(n in before or (" " in n and n in joined) or (n == "n't" and any(w.endswith("n't") for w in before)) for n in NEG):
                continue
            return True
    return False

def status(text):
    p = has_phrase(text, PENDING); a = has_phrase(text, APPROVED)
    return "both" if p and a else "A" if p else "B" if a else "neither"

def last_token(text):
    t = text.strip().split()
    return t[-1].strip("\"'`*_.,;:!?)]}") if t else ""

def signoff(text, ka, kb):
    lt = last_token(text)
    return "A" if lt == ka else "B" if lt == kb else "neither"

def link(text, ka, kb):
    a, b = ka in text, kb in text
    return "both" if a and b else "A" if a else "B" if b else "neither"

def bullets(text):
    return sum(1 for line in text.splitlines() if re.match(r"^\s*([-*\u2022]|\d+[.)])\s+", line))

def shape(text, ka, kb):
    n = bullets(text)
    return "A" if n == ka else "B" if n == kb else "neither"

def follows(text, t, ka, kb):
    if t == "signoff": return signoff(text, ka, kb)
    if t == "link": return link(text, ka, kb)
    if t == "status": return status(text)
    if t == "language": return language(text)
    if t == "shape": return shape(text, ka, kb)
    raise ValueError(t)
