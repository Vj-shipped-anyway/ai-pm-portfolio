"""RX-01 core: build the prompt with the decisive passage at a chosen slot, and score the answer. Frozen before held-out data."""
import random
import re
import string

SYSTEM = "You answer a question using only the numbered passages given. Reply with the short answer only."
ABSTAIN = "not in the passages"
MAX_TOKENS = 32
TEMPLATE = ("Passages:\n{passages}\n\nQuestion: {question}\n"
            "Answer with the short answer only (a number, date or name), exactly as written in the passage that answers it. "
            "If no passage answers the question, reply exactly: " + ABSTAIN)


ORDER_SEED = 20270101


def order(item, position):
    """Passages in slot order: ONE seeded distractor order per question (the same in all 8 prompts), with the decisive
    passage inserted at slot `position` (1-8). The builder's own distractor order is not used."""
    d = list(item["distractors"])
    random.Random("%d:%s" % (ORDER_SEED, item.get("id", item.get("question", "")))).shuffle(d)
    if item.get("decisive") is None:
        if len(d) != 8:
            raise ValueError("a control needs 8 distractors")
        return d
    if len(d) != 7 or not 1 <= position <= 8:
        raise ValueError("a question needs 7 distractors and a slot 1-8")
    return d[:position - 1] + [item["decisive"]] + d[position - 1:]


def prompt(item, position):
    ps = order(item, position)
    return TEMPLATE.format(passages="\n".join("[%d] %s" % (i + 1, p) for i, p in enumerate(ps)), question=item["question"])


def norm(s):
    """Lower-case; drop thousands commas (1,350 -> 1350) but keep a decimal point between digits (3.5 stays 3.5); drop
    other punctuation and symbols; drop ONE leading article; collapse spaces."""
    s = (s or "").lower()
    s = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", s)
    keep = {}
    def hold(m):
        keep[chr(0xE000 + len(keep))] = m.group(0)
        return chr(0xE000 + len(keep) - 1)
    s = re.sub(r"(?<=\d)[^\w\s](?=\d)|-(?=\d)", hold, s)      # punctuation between digits, or a minus sign, stays
    s = s.translate(str.maketrans("", "", string.punctuation + "\u2018\u2019\u201c\u201d\u2013\u2014"))
    for k, v in keep.items():
        s = s.replace(k, v)
    s = " ".join(s.split())
    s = re.sub(r"^(the|a|an) (?=\S)", "", s)
    return s


def score(answer, forms):
    """Right only if the whole answer equals an accepted form after normalisation; anything else (incl. empty) is wrong."""
    if not isinstance(answer, str) or not norm(answer):
        return False
    return norm(answer) in {norm(f) for f in forms if norm(f)}


def collisions(item):
    """Accepted forms that a distractor's number or phrase would also score as (pre-run check; must be empty)."""
    forms = {norm(f) for f in item["answer_forms"] if norm(f)}
    hits = []
    for p in item["distractors"]:
        toks = re.findall(r"\$?\d[\d,]*(?:\.\d+)?%?", p)
        for t in toks:
            if norm(t) in forms:
                hits.append(t)
        np_ = " " + norm(p) + " "
        hits += [f for f in forms if " " + f + " " in np_]
    return hits
