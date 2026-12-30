"""Suspicious Activity Writer. The engine writes the narrative; the body traces every sentence to a transaction."""
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, load, project, rows, strays

trace = project(__file__, "narrative_trace")
TXNS = load(__file__, "example_txns.csv")


@app(__file__, emoji="🕵️", name="Suspicious Activity Writer", group="Fraud and disputes",
     line="Drafts the narrative of a suspicious activity report with every sentence tied to a transaction",
     engine_does="Finds the pattern in the transactions and tells it in order, in plain sentences",
     body_does="Compares each date, amount, channel and name with the cited record. An untraced sentence stops the draft",
     system="You write narratives for suspicious activity reports. State what happened, in date order. No opinions about guilt and nothing that is not in the records.",
     inputs={"case_id": "Case", "transactions": "Transactions (CSV)"},
     samples={"Cash deposits, then a wire out": {"case_id": "EX-1", "transactions": TXNS},
              "One large wire": {"case_id": "EX-2", "transactions": TXNS}})
def run(x, engine, body):
    mine = [r for r in rows(x.transactions) if r["case_id"] == x.case_id.strip()]
    if not mine:
        return body.hold("No transactions for this case", x.case_id)
    path = Path(tempfile.mkdtemp()) / "t.csv"
    path.write_text(x.transactions, encoding="utf-8")
    ledger = trace.load_records(str(path))
    listed = "\n".join("%s: on %s the account %s $%s by %s%s" % (r["txn_id"], r["date"], "received" if r["direction"] == "in" else "sent", r["amount"], r["channel"],
                                                                 (" from " if r["direction"] == "in" else " to ") + r["counterparty"] if r["counterparty"] else "") for r in mine)
    body.fact("Records for case %s" % x.case_id, listed)

    def draft(n):
        return " ".join("%s [txn: %s]." % (re.sub(r"\s*\((T-\w+(, )?)+\)", "", s["text"]).strip().rstrip("."), ", ".join(s["txn_ids"])) for s in n["sentences"])

    def test(n):
        for r in trace.analyse(draft(n), ledger, x.case_id.strip()):
            body.check("Sentence %d traces to its records" % r["n"], r["status"] == "traced",
                       "; ".join(d for _, d in r["findings"]) or ("states no fact that can be checked" if r["status"] == "unchecked" else ", ".join(r["ids"])))
        body.check("The pattern adds no new figure", not strays(n["pattern_seen"], listed), strays(n["pattern_seen"], listed))
        body.check("The pattern is about the whole case, not one transaction", len(mine) == 1 or not re.search(r"\d{4}-\d\d|\$\d|T-\w+\d", n["pattern_seen"]), n["pattern_seen"])
        used = {i for s in n["sentences"] for i in s["txn_ids"]}
        body.check("No transaction left out", {r["txn_id"] for r in mine} <= used, sorted({r["txn_id"] for r in mine} - used))

    n = engine.until("Transactions:\n%s\n\nWrite one sentence for each transaction, or one for a group on the same pattern. Give the date as written, the amount as written, "
                     "the channel and the other party. List the transaction ids behind each sentence. Do not add totals. Then say in one sentence what the transactions look like taken together, without dates or amounts." % listed,
                     {"sentences": [{"text": str, "txn_ids": [tuple(r["txn_id"] for r in mine)]}], "pattern_seen": str}, test)
    body.finish("Draft narrative for the investigator", draft(n) + "\n\nPattern to look at: " + (n["pattern_seen"] if len(mine) > 1 else "none, there is only one transaction"), held="The investigator writes this one")
