"""Closed-world reading, for apps whose answer moves money or goes to a customer.

Every word of the message must be accounted for, or a person reads it. A word is accounted for when it sits inside
a value the body has already verified (an amount, an account, a name), or in the short list of plain words the app
expects. Everything else, such as "after", "until" or "not", goes to a person. So do symbols that change a figure
(%, /, +, ?, ½, ~, <, a minus sign, any letter outside the Latin alphabet) and every number that is not a verified value. The code does not try to know which words are dangerous;
it only knows which words are expected. That is why new wording does not get past it.
"""
import re

PLAIN = set("""a an the of to on at by for in with and is are be this that our your my we you it its
please kindly hi hello dear thanks thank regards kind best sincerely cheers team good morning afternoon""".split())
DATES = "monday tuesday wednesday thursday friday january february march april june july august september october november december".split()  # never "may"
TITLES = {"LLC", "LLP", "LP", "NA", "PLC", "INC", "CO", "AG", "SA", "BV", "USA", "UK"}
ALLOWED = re.compile(r"[A-Za-z0-9\s.,:;'’\"()$@&/#_-]")
TOKEN = re.compile(r"[A-Za-z]+(?:['’][A-Za-z]+)?|\d+(?:st|nd|rd|th)\b|\d[\d,.]*|[%?/+×€£¥]")
EMAIL = re.compile(r"<?[\w.+-]+@[\w-]+(?:\.[\w-]+)+>?")


def unexplained(text, values, words, plain=True, ordinals=False):
    """The words, numbers (ordinals such as 30th too, unless allowed) and figure-changing symbols of text that are neither inside a verified value nor expected.
    A figure is taken out once for each time it is given, so a second copy of the same amount still counts; a name, every time."""
    rest = EMAIL.sub(" ", text)
    minus = re.findall(r"(?<![\w-])-\s?[$€£\d]|\(\s?(?:[$€£]|USD|EUR|GBP)?\s?\d", rest)  # a minus or an accounting bracket before a figure
    for v in sorted((str(v).strip() for v in values if v and str(v).strip()), key=len, reverse=True):
        rest = re.sub(r"(?<![\w$€£])%s(?![\w%%])" % re.escape(v), " ", rest, count=1 if re.fullmatch(r"[$€£]?[\d,. ]+%?( ?[A-Z]{3})?|[A-Z]{3} ?[\d,. ]+", v) else 0)  # an amount once, a name or reference every time
    odd = [c for c in rest if not ALLOWED.fullmatch(c)] + minus  # ½ ~ < − 暂, or a minus before a figure
    known = (PLAIN if plain else set()) | {w.lower() for w in words}
    out = [t for t in TOKEN.findall(rest) if not (ordinals and re.fullmatch(r"\d{1,2}(st|nd|rd|th)", t)) and (not t[0].isalpha() or t.lower() not in known)]
    return list(dict.fromkeys([t.rstrip(".,") for t in out if t.rstrip(".,")] + odd))


STOP = set("""hold holding stop do don't dont not no pay paying payment wait until pending dispute disputed settled settle send sending
cancel cancelled canceled release released approve approved approval review reviewed audit call called unless after before only never
monday tuesday wednesday thursday friday saturday sunday today tomorrow freeze frozen void reject rejected urgent confirm confirmed check
checked first later instead new changed update updated account bank wire already paid half partial please part split""".split())


def name_ok(name, text):
    """A sender's or payee's name: in the text, one to five words, each capitalised or an initial, no digits, no word
    in capitals (PENDING is a status, not a name), and no word that gives an order or a status ('Hold Until Monday' is not a name)."""
    words = name.replace(",", " ").split()
    return 0 < len(words) <= 5 and name.strip() in text and all(re.fullmatch(r"[A-Z](?:[a-z'’&.-][\w'’&.-]*)?\.?", w) or w.rstrip(".") in TITLES for w in words) \
        and not any(w.lower().strip(".,") in STOP for w in words)


SIGNOFF = r"(?:thanks|thank you|regards|kind regards|best|sincerely|cheers)\W*"


def signer(name, text):
    """A signer's name counts only on the sign-off: '- J. Ortiz', 'Thanks, Sam', or the line after 'Thanks,'."""
    lines = [l.strip() for l in text.strip().splitlines() if l.strip()]
    if not sender(name, text) or not lines:
        return False
    n = re.escape(name.strip())
    if re.search(r"(?:^|[.!]\s+)-\s*%s\b|^%s%s\b" % (n, SIGNOFF, n), lines[-1], re.I) or re.search(r"\s-\s*%s\b" % n, lines[-1]):
        return True
    return len(lines) > 1 and re.fullmatch(SIGNOFF, lines[-2], re.I) is not None and lines[-1].startswith(name.strip())


REQUEST = r"(?:(?:hi|hello|dear)\b[^,.\n]{0,30},\s*)?(?:please |kindly )?(?:pay|wire|send|disburse|remit|transfer|release)\b"


def lines_of(text):
    return [t.strip() for l in text.splitlines() for t in re.split(r"(?<=[.!?])\s+", l) if t.strip()]


def asks(text, amount, also=()):
    """The sentences that carry the amount, unless each one is a request ('Please wire 5,000.00 USD for invoice INV-1.').
    A receipt ('Thank you for your payment of ...'), a statement ('The funds are with ...') or any other shape is returned,
    for a person to read. 'also' lists further exact shapes an app accepts, such as an invoice line."""
    a = amount.strip()
    if not a:
        return ["no amount"]
    return [t for t in lines_of(text) if a in t and not re.match(REQUEST, t, re.I) and not any(re.fullmatch(s, t, re.I) for s in also)]


GREETING = r"(?:hi|hello|dear|good (?:morning|afternoon))(?: [A-Za-z ]{1,25})?,"
CLOSING = r"(?:thanks|thank you|regards|kind regards|best|best regards|sincerely|cheers)[,.!]?"
HEADER = r"(?:from|to|cc|subject|date): .*"


def grammar(text, request, more=(), stop="-----Original message-----"):
    """The whole message, sentence by sentence, against a fixed grammar: headers, a greeting, exactly one request sentence
    (the app's exact shape), the app's other exact lines, a closing and the signer's name on the last line. Anything else
    in the message is returned, for a person to read. Text after 'stop' (a quoted earlier mail) is left to the app's own checks."""
    body = text.split(stop)[0]
    lines = [l.strip() for l in body.strip().splitlines() if l.strip()]
    odd, asked = [], 0
    for i, l in enumerate(lines):
        if re.fullmatch(HEADER, l, re.I):
            continue
        last = i == len(lines) - 1
        for t in re.split(r"(?<=[.!?])(?<!\s[A-Z]\.)\s+(?=[A-Z])|(?<=,)\s+(?=(?:please|kindly)\b)", l, flags=re.I):
            t = t.strip()
            if re.fullmatch(request, t, re.I):
                asked += 1
            elif re.fullmatch(GREETING, t, re.I) or re.fullmatch(CLOSING, t, re.I) or any(re.fullmatch(m, t, re.I) for m in more):
                pass
            elif re.fullmatch(CLOSING + r" (.+)", t, re.I) and last and sender(re.fullmatch(CLOSING + r" (.+)", t, re.I).group(1), text):
                pass  # 'Thanks, Sam'
            elif last and sender(t, text):
                pass  # the signer's name, alone on the last line
            else:
                odd.append(t)
    return odd + (["%d request sentences, not one" % asked] if asked != 1 else [])


def sender(name, text):
    """A sign-off name: one or two plain name words, and the name in the From line when the message has one."""
    n = name.strip()
    head = re.search(r"(?im)^from: *([^<\n]+?) *<", text)
    return 0 < len(n.split()) <= 2 and name_ok(n, text) and (head is None or n.lower() in head.group(1).lower())


def plain_id(v):
    """An invoice number or a reference: at most two letter groups and none of them an order or a status ('INV-34086', not 'INV-34086-DO-NOT-PAY')."""
    groups = re.findall(r"[A-Za-z]+", v)
    return bool(re.fullmatch(r"[\w/.-]*\d[\w/.-]*", v.strip())) and len(groups) <= 2 and not any(g.lower() in STOP for g in groups) and len(v.strip()) <= 24
