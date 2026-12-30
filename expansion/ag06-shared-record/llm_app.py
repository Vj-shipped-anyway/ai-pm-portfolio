"""Exposure Booker. The engine reads the desks' credit memos; the body books them as competing agents on one real record and audits for lost updates."""
import os
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from engine import app, cite, number, project, strays

ex = project(__file__, "exposure")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from closed import name_ok, unexplained  # noqa: E402

DESK = r"desk [a-z]|[\w ]{0,20}desk|treasury|commercial real estate|trade finance|corporate banking|middle market|equipment finance|leasing|small business|private bank"
EXPECTED = ("desk new revolving line equipment loan term fx standby letter of credit treasury commercial real estate trade finance "
            "mortgage existing unchanged warehouse property building usd million k m").split()
MONEY = re.compile(r"(?:[$€£]|\b(?:USD|EUR|GBP) ?)(?:\d[\d,.]*\d|\d)(?: ?(?:k|m|million|bn|billion)\b)?|\b(?:\d[\d,.]*\d|\d) ?(?:k|m|million|bn|billion)\b", re.I)


def book(arm, plan):
    """Every desk is an agent with its own SQLite connection; they take turns one statement at a time, the worst case for a read-then-write."""
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "exposure.db")
        ex.setup(path)
        committed = []
        gens = [ex.agent(arm, ex.connect(path, 1000), incs, committed) for incs in plan]
        while gens:
            gens = [g for g in gens if next(g, StopIteration) is not StopIteration]
        return ex.audit(path, [i for incs in plan for i in incs], committed)


@app(__file__, emoji="🧮", name="Exposure Booker", group="Agents and tools",
     line="Reads new facilities from several desks' credit memos and test-books them on a copy of one borrower's exposure record, to show none is lost",
     engine_does="Finds each desk's new facility amounts in the memos, however they are written",
     body_does="Checks each facility's sentence is in the memos and holds one dollar amount, and that every other word of the memos is an expected one, so a declined, pending or conditional facility goes to a person. Then it test-books them on a copy of the record with the project's reference agents, with and without a version check",
     system="You read credit memos from a bank's lending desks. List each new facility with its desk and its amount exactly as printed.",
     inputs={"memos": "The desks' memos for one borrower"},
     samples={"Two desks": {"memos": "Desk A: new revolving line of $2,500,000 for Harbor Foods.\nDesk B: new equipment loan of $750,000 for Harbor Foods."},
              "Three desks, mixed formats, one existing loan": {"memos": "Treasury desk - Harbor Foods: new FX line, USD 1.2 million.\nCommercial real estate: new term loan on the Elm St warehouse, $3,400,000. The existing $900,000 mortgage is unchanged.\n"
                                                      "Trade finance: new standby letter of credit for $480k, Harbor Foods."}})
def run(x, engine, body):
    a = engine.ask("Memos:\n%s\n\nList every NEW facility (not existing ones): its desk, the sentence that adds it word for word, its amount as printed, and any named property it is secured on. "
                   "Then list each existing facility's amount as printed, the borrower's name, and each desk name as printed." % x.memos,
                   {"facilities": [{"desk": str, "quote": str, "amount_as_printed": str, "named_property": str}], "existing_amounts_as_printed": [str], "borrower": str, "desk_names_as_printed": [str]})
    rows, plan, shown = a["facilities"], [], []
    body.check("Between 1 and 8 new facilities", 0 < len(rows) <= 8, "%d listed" % len(rows))
    body.check("No sentence is used twice", len({f["quote"].strip().lower() for f in rows}) == len(rows))
    for f in rows:
        line = next((l for l in x.memos.splitlines() if f["quote"].strip() and f["quote"].strip() in l), "")
        body.check("%s: the sentence sits on that desk's line" % (f["desk"] or "?"), bool(f["desk"].strip()) and line.startswith(f["desk"].strip()), line)
        body.check("%s: the amount is written the usual way" % (f["desk"] or "?"), all(re.fullmatch(r"(?:\$|USD ?)(?:\d{1,3}(?:,\d{3})*(?:\.\d{2})?|\d+(?:\.\d{1,2})? ?(?:k|m|million|bn|billion))", m.strip(), re.I) for m in MONEY.findall(f["quote"])), f["quote"])
        q, tag = f["quote"], f["desk"] or "?"
        money = MONEY.findall(q)
        body.check("%s: the sentence is in the memos and says new" % tag, cite(q, x.memos) and bool(re.search(r"\bnew\b", q, re.I)) and not re.search(r"\bexisting\b", q, re.I), q)
        body.check("%s: one dollar amount in the sentence, the one listed" % tag, len(money) == 1 and bool(re.match(r"\$|USD", money[0], re.I)) and not strays(f["amount_as_printed"], money[0])
                   and any(ch.isdigit() for ch in f["amount_as_printed"]), "%s (sentence has %s)" % (f["amount_as_printed"], ", ".join(money) or "no amount"))
        if len(money) == 1:
            try:
                plan.append([round(number(re.sub(r"(?i)USD|\$", "", money[0])) * 100)])  # the memo's own figure, not the engine's copy
                shown.append("%s: %s" % (tag, money[0]))
            except ValueError as e:
                body.check("%s: the amount can be read" % tag, False, str(e))
    desks = [d for d in a["desk_names_as_printed"] if re.search(r"(?m)^%s *(:| -)" % re.escape(d.strip()), x.memos) and re.fullmatch(DESK, d.strip(), re.I)]  # a desk is a line's label
    names = desks + [n for n in [a["borrower"]] if name_ok(n, x.memos)] + [f["named_property"] for f in rows if len(f["named_property"].split()) <= 4 and re.search(r"\bon (?:the )?%s\b" % re.escape(f["named_property"].strip() or "@"), f["quote"])]
    old = [m for m in a["existing_amounts_as_printed"] if re.fullmatch(MONEY, m.strip()) and re.search(r"\bexisting\b[^.]*%s[^.]*\bunchanged\b" % re.escape(m.strip()), x.memos, re.I)]
    left = unexplained(x.memos, [m for f in rows for m in MONEY.findall(f["quote"])] + old + names, EXPECTED)
    body.check("Every amount in the memos is listed once, as new or as existing", len(MONEY.findall(x.memos)) == len(rows) + len(old), "%d amounts in the memos, %d listed" % (len(MONEY.findall(x.memos)), len(rows) + len(old)))
    body.check("Every other word of the memos is an expected one", not left, "a person reads: " + ", ".join(left) if left else "nothing else in them")
    if body.failed:
        return body.hold("A person books these", body.failed)
    want = sum(p[0] for p in plan)
    for arm, label in (("naive", "Read, then write"), ("optimistic", "Write only if the version is unchanged")):
        r = book(arm, plan)
        body.fact("Test booking on a copy of the record: " + label, {"booked": "$%s of $%s" % (format((want - r["lost_cents"]) // 100, ","), format(want // 100, ",")), "facilities lost": len(r["lost_updates"])})
    body.finish("Ready to book: $%s across %d facilit%s" % (format(want // 100, ","), len(rows), "y" if len(rows) == 1 else "ies"), shown, held="A person books these")
