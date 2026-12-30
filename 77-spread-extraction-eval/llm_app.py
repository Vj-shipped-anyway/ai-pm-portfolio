"""Financial Statement Reader. The engine reads any layout; the body makes the arithmetic prove it."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, load, project, rows

spread = project(__file__, "spread_eval")
FIELDS = spread.FIELDS[:9]  # the income statement
DOCS = {r["doc_id"]: re.split(r"BALANCE SHEET|STATEMENT OF FINANCIAL POSITION", r["text"])[0].strip() for r in rows(load(__file__, "statements.csv"))}


@app(__file__, emoji="🧮", name="Financial Statement Reader", group="Lending",
     line="Pulls an income statement out of plain text, whatever the borrower calls each line",
     engine_does="Matches 'Finance costs' to interest and 'Profit for the year' to net income, in any layout",
     body_does="Adds it up. Revenue less costs must reach net income, and every number must be on the page",
     system="You read company income statements and copy numbers exactly. You never calculate or guess a number.",
     inputs={"statement": "Income statement, pasted as text"},
     samples={"A British-style statement": {"statement": DOCS["S001"]},
              "In thousands, oldest year first": {"statement": DOCS["S016"]}})
def run(x, engine, body):
    printed = {int(n.replace(",", "")) for n in re.findall(r"\d[\d,]*", x.statement)}
    thousands = bool(re.search(r"in thousands", x.statement, re.I))
    body.fact("The page", "%d numbers printed%s" % (len(printed), ", stated in thousands" if thousands else ""))

    head = next((re.findall(r"\b20\d\d\b", ln) for ln in x.statement.splitlines() if len(re.findall(r"\b20\d\d\b", ln)) > 1), [])
    year = max(head or re.findall(r"\b20\d\d\b", x.statement), default="latest")   # a date in a footnote is not a column
    column = head.index(year) if year in head else 0
    in_column = set()
    for ln in x.statement.splitlines():
        cells = [int(n.replace(",", "")) for n in re.findall(r"(?<!\w)\d[\d,]*(?!\w)", ln)]
        if len(cells) == max(1, len(head)):
            in_column.add(cells[column])

    def test(a):
        other = ["%s = %s" % (f, a[f]) for f in FIELDS if abs(a[f]) not in in_column]
        body.check("Every number is in the %s column" % year, not other, other)
        missing = ["%s = %s" % (f, a[f]) for f in FIELDS if abs(a[f]) not in printed]
        body.check("Every number is printed on the page", not missing, missing or "%d of %d found" % (len(FIELDS), len(FIELDS)))
        for name, result, plus, minus in spread.IDENTITIES[:4]:
            want = sum(a[f] for f in plus) - sum(abs(a[f]) for f in minus)
            body.check("%s adds up" % name.replace("_", " ").capitalize(), abs(want - a[result]) <= (1 if thousands else 0.5),
                       "%s - %s = %s, page says %s" % (format(a[plus[0]], ","), format(abs(a[minus[0]]), ","), format(want, ","), format(a[result], ",")))

    a = engine.until("%s\n\nCopy the figures for %s only. Check which column has %s above it. Interest covers any finance cost. "
                     "Write plain whole numbers without commas." % (x.statement, year, year), {f: int for f in FIELDS}, test)
    scale = 1000 if thousands else 1
    body.finish("Spread ready for %s" % year, "\n".join("%-20s $%s" % (f.replace("_", " "), format(a[f] * scale, ",")) for f in FIELDS),
                held="An analyst reads this one")
