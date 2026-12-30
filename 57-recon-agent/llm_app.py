"""Reconciliation Agent. The engine proposes which ledger lines belong together; the body re-adds them before anything posts."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, load, project, rows

recon = project(__file__, "recon_agent")
A, B = load(__file__, "example_ledger_a.csv"), load(__file__, "example_ledger_b.csv")


def ledger(text, side):
    lines = [recon._row(side, raw, n, side) for n, raw in enumerate(rows(text), 2)]
    return {r["id"]: r for r in lines}


def pick(text, *ids):
    lines = text.strip().splitlines()
    return "\n".join([lines[0]] + [ln for ln in lines if ln.split(",")[0] in ids])


BOOK = pick(B, *["GL-00000%d" % i for i in range(1, 8)])


@app(__file__, emoji="⚖️", name="Reconciliation Agent", group="Payments and treasury",
     line="Matches a bank line to the right book entries, even when a fee or a batch hides the match",
     engine_does="Finds the book lines that explain the bank line and names the reason",
     body_does="Re-adds the amounts, compares references, dates and names, and lets only exact matches post by themselves",
     system="You reconcile a bank statement with the general ledger. A bank line can match one book line exactly, one book line less a small bank fee, or several book lines paid as one batch.",
     inputs={"bank": "One bank line (CSV)", "book": "Open book lines (CSV)"},
     samples={"Three invoices paid as one batch": {"bank": pick(A, "BK-000003"), "book": BOOK},
              "An ordinary receipt": {"bank": pick(A, "BK-000001"), "book": BOOK}})
def run(x, engine, body):
    bank, book = next(iter(ledger(x.bank, "A").values())), ledger(x.book, "B")
    body.fact("Bank line", "%s  %s %s  %s  ref %s" % (bank["id"], recon.money(bank["cents"]), bank["currency"], bank["name"], bank["ref_raw"]))
    params = recon.DEFAULT_PARAMS

    def test(m):
        lines = [book[i] for i in m["book_ids"] if i in book]
        if body.check("The book lines exist", lines and len(lines) == len(m["book_ids"]), ", ".join(m["book_ids"]) or "none chosen"):
            wrong = recon.rule_problems(m["rule"], bank, lines, params)
            body.check("The match holds up", not wrong, wrong or recon.evidence_lines(m["rule"], bank, lines))

    m = engine.until("Bank line:\n%s\n\nOpen book lines:\n%s\n\nWhich book lines explain the bank line? First compare the bank reference with the reference and "
                     "batch_id columns.\nref_exact: one book line, same reference and amount\nref_fee: one book line, same reference, bank amount smaller by a fee\n"
                     "batch_sum: several book lines whose batch_id is the bank reference and which add up to the bank amount" % (x.bank, x.book),
                     {"why": str, "rule": ("ref_exact", "ref_fee", "batch_sum"), "book_ids": [str]}, test)
    if body.failed:
        return body.hold("Left open for an analyst", body.failed)
    evidence = recon.evidence_lines(m["rule"], bank, [book[i] for i in m["book_ids"]])
    rivals = [i for i, b in book.items() if i not in m["book_ids"] and b["cents"] == bank["cents"] and b["ref_raw"] and b["ref_raw"].strip().lower() == book[m["book_ids"][0]]["ref_raw"].strip().lower()]
    if rivals or any("differ" in e for e in evidence):
        return body.hold("Match found, waiting for a reviewer", ["%s could match too" % i for i in rivals] + evidence)
    if recon.GATE_POLICY[m["rule"]] != "auto":
        return body.hold("Match found, waiting for a reviewer", "%s = %s\n%s, so a person confirms it."
                         % (bank["id"], " + ".join(m["book_ids"]), recon.GATE_WHY[m["rule"]].capitalize()))
    body.finish("Ready to post", "%s = %s\n%s" % (bank["id"], " + ".join(m["book_ids"]), "\n".join(evidence)), proved="Code compared the reference, the amount, the dates and the names, and found no second match.")
