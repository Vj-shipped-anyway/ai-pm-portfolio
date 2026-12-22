"""Turn the downloaded filings into two tables: obs (one row per loan per filing) and prop (its properties).

The filings come in two layouts (typed columns, or text with MM-DD-YYYY dates) and three ways of
listing properties (on the loan row, as property_0_..., or as extra rows numbered 4.01, 4.02).

    python3 load.py FILINGS_DIR OUT.duckdb
"""
import glob, os, re, sys, tempfile
from multiprocessing import Pool
import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

NUM, DATE, TEXT, FLAG = "DOUBLE", "DATE", "VARCHAR", "BOOLEAN"
LOAN = {
    "period_end": ("reportingPeriodEndDate", DATE), "originator": ("originatorName", TEXT),
    "orig_date": ("originationDate", DATE), "orig_amount": ("originalLoanAmount", NUM),
    "term": ("originalTermLoanNumber", NUM), "maturity": ("maturityDate", DATE),
    "orig_rate": ("originalInterestRatePercentage", NUM), "io_term": ("originalInterestOnlyTermNumber", NUM),
    "amort_term": ("originalAmortizationTermNumber", NUM), "lien": ("lienPositionSecuritizationCode", TEXT),
    "structure": ("loanStructureCode", TEXT), "io": ("interestOnlyIndicator", FLAG), "balloon": ("balloonIndicator", FLAG),
    "modified": ("modifiedIndicator", FLAG), "n_props": ("NumberPropertiesSecuritization", NUM),
    "ard": ("hyperAmortizingDate", DATE), "bal_securitization": ("scheduledPrincipalBalanceSecuritizationAmount", NUM),
    "pi0": ("periodicPrincipalAndInterestPaymentSecuritizationAmount", NUM),
    "bal_begin": ("reportPeriodBeginningScheduleLoanBalanceAmount", NUM),
    "bal": ("reportPeriodEndActualBalanceAmount", NUM), "bal_sched": ("reportPeriodEndScheduledLoanBalanceAmount", NUM),
    "rate": ("reportPeriodInterestRatePercentage", NUM), "due": ("totalScheduledPrincipalInterestDueAmount", NUM),
    "paid_through": ("paidThroughDate", DATE), "status": ("paymentStatusLoanCode", TEXT),
    "advanced": ("totalPrincipalInterestAdvancedOutstandingAmount", NUM),
    "ss_date": ("mostRecentSpecialServicerTransferDate", DATE), "ss_return": ("mostRecentMasterServicerReturnDate", DATE),
    "workout": ("workoutStrategyCode", TEXT), "mod_date": ("lastModificationDate", DATE), "mod_code": ("modificationCode", TEXT),
    "mod_maturity": ("postModificationMaturityDate", DATE), "mod_rate": ("postModificationInterestPercentage", NUM),
    "loss": ("realizedLossToTrustAmount", NUM), "liq_code": ("liquidationPrepaymentCode", TEXT),
    "liq_date": ("liquidationPrepaymentDate", DATE),
}
PROP = {
    "name": ("propertyName", TEXT), "address": ("propertyAddress", TEXT), "city": ("propertyCity", TEXT),
    "state": ("propertyState", TEXT), "zip": ("propertyZip", TEXT), "county": ("propertyCounty", TEXT),
    "type": ("propertyTypeCode", TEXT), "sqft": ("netRentableSquareFeetNumber", NUM), "units": ("unitsBedsRoomsNumber", NUM),
    "built": ("yearBuiltNumber", NUM), "renovated": ("yearLastRenovated", NUM),
    "val0": ("valuationSecuritizationAmount", NUM), "val0_date": ("valuationSecuritizationDate", DATE),
    "val": ("mostRecentValuationAmount", NUM), "val_date": ("mostRecentValuationDate", DATE), "val_src": ("mostRecentValuationSourceCode", TEXT),
    "occ0": ("physicalOccupancySecuritizationPercentage", NUM), "occ": ("mostRecentPhysicalOccupancyPercentage", NUM),
    "pstatus": ("propertyStatusCode", TEXT), "defeased": ("DefeasedStatusCode", TEXT),
    "ten1": ("largestTenant", TEXT), "ten1_sf": ("squareFeetLargestTenantNumber", NUM), "ten1_exp": ("leaseExpirationLargestTenantDate", DATE),
    "ten2_sf": ("squareFeetSecondLargestTenantNumber", NUM), "ten2_exp": ("leaseExpirationSecondLargestTenantDate", DATE),
    "ten3_sf": ("squareFeetThirdLargestTenantNumber", NUM), "ten3_exp": ("leaseExpirationThirdLargestTenantDate", DATE),
    "fin_start": ("mostRecentFinancialsStartDate", DATE), "fin_end": ("mostRecentFinancialsEndDate", DATE),
    "rev0": ("revenueSecuritizationAmount", NUM), "rev": ("mostRecentRevenueAmount", NUM),
    "noi0": ("netOperatingIncomeSecuritizationAmount", NUM), "noi": ("mostRecentNetOperatingIncomeAmount", NUM),
    "ncf0": ("netCashFlowFlowSecuritizationAmount", NUM), "ncf": ("mostRecentNetCashFlowAmount", NUM),
    "ds": ("mostRecentDebtServiceAmount", NUM),
    "dscr0": ("debtServiceCoverageNetOperatingIncomeSecuritizationPercentage", NUM),
    "dscr0_ncf": ("debtServiceCoverageNetCashFlowSecuritizationPercentage", NUM),
    "dscr": ("mostRecentDebtServiceCoverageNetOperatingIncomePercentage", NUM),
    "dscr_ncf": ("mostRecentDebtServiceCoverageNetCashFlowpercentage", NUM),
}


def cast(col, kind):
    if col is None:
        return f"NULL::{kind}"
    text = f"nullif(trim(\"{col}\"::VARCHAR), '')"
    if kind == NUM:
        return f"try_cast({text} AS DOUBLE)"
    if kind == DATE:
        return f"coalesce(try_cast({text} AS TIMESTAMP)::DATE, try_strptime({text}, '%m-%d-%Y')::DATE)"
    if kind == FLAG:
        return f"try_cast({text} AS BOOLEAN)"
    return f"regexp_replace({text}, '\\.0+$', '')"


def read(job):
    """One worker: pull the wanted fields out of a share of the filings, still as text."""
    files, part = job
    loans, props, bad = [], [], []
    loan_cols = {c.lower(): k for k, (c, _) in LOAN.items()}
    prop_cols = {c.lower(): k for k, (c, _) in PROP.items()}
    for f in files:
        trust, base = f.split(os.sep)[-2:]
        try:
            t = pq.read_table(f)
        except (pa.ArrowException, OSError) as e:
            bad.append((f, str(e)[:120]))
            continue
        plan = {}
        for c in t.column_names:
            m = re.match(r"property_(\d+)_(.+)", c)
            idx, name = (int(m.group(1)), m.group(2).lower()) if m else (-1, c.lower())
            if name in prop_cols:
                plan[c] = (idx, prop_cols[name])
            if idx == -1 and (name in loan_cols or name == "assetnumber"):
                plan[c] = (None, loan_cols.get(name, "asset"))
        n = t.num_rows
        lrow = [{"trust": trust, "accession": base[:-8]} for _ in range(n)]
        prow = [{} for _ in range(n)]
        for c, (idx, key) in plan.items():
            for i, v in enumerate(t.column(c).to_pylist()):
                if v is None or v == "" or v != v:
                    continue
                if idx is None:
                    lrow[i][key] = str(v)
                else:
                    prow[i].setdefault(idx, {})[key] = str(v)
        for i in range(n):
            loans.append(lrow[i])
            for idx, p in prow[i].items():
                if "name" in p or "type" in p:
                    props.append({"trust": trust, "accession": base[:-8], "asset": lrow[i].get("asset"), "idx": str(idx), **p})
    for rows, spec, kind in ((loans, LOAN, "obs"), (props, PROP, "prop")):
        names = ["trust", "accession", "asset"] + (["idx"] if kind == "prop" else []) + list(spec)
        pq.write_table(pa.table({k: pa.array([r.get(k) for r in rows], pa.string()) for k in names}), f"{part}.{kind}")
    return bad


def main():
    src, out = sys.argv[1:3]
    files = sorted(glob.glob(os.path.join(src, "*", "*.parquet")))
    n = os.cpu_count() or 1
    with tempfile.TemporaryDirectory() as tmp, Pool(n) as pool:
        chunks = [files[i::n * 4] for i in range(n * 4)]
        bad = sum(pool.map(read, [(c, f"{tmp}/{i}") for i, c in enumerate(chunks)], chunksize=1), [])
        if os.path.exists(out):
            os.remove(out)
        db = duckdb.connect(out)
        for kind, spec, extra in (("obs", LOAN, ""), ("prop", PROP, ", idx::INTEGER AS idx")):
            cols = ", ".join(f"{cast(k, t)} AS {k}" for k, (_, t) in spec.items())
            db.execute(f"CREATE TABLE {kind} AS SELECT trust, accession, {cast('asset', TEXT)} AS asset{extra}, {cols} "
                       f"FROM read_parquet('{tmp}/*.{kind}')")
    n = db.execute("SELECT (SELECT count(DISTINCT accession) FROM obs), (SELECT count(DISTINCT trust) FROM obs), "
                   "(SELECT count(*) FROM obs), (SELECT count(*) FROM prop)").fetchone()
    print(f"files {len(files)}, filings {n[0]}, trusts {n[1]}, loan rows {n[2]}, property rows {n[3]}, unreadable files {len(bad)}")
    for b in bad[:10]:
        print("unreadable", *b)


if __name__ == "__main__":
    main()
