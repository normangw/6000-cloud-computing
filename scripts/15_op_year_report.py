"""Per-year report for an Open Payments Parquet year (descriptive; pyarrow only, no Spark; run after the Spark job has finished).
For year Y: Parquet rows and size, columns, months present (rows per month), share of rows with a non-null NPI, distinct paying manufacturers
(by ID and by name), total payment amount, and the match rate to Part B (share of Part B class doctors that year with at least one payment row).
Writes a NEW file outputs/tables/op_year_report_<year>_<date>.csv. Usage: python -I scripts/15_op_year_report.py <project_root> <year> <date>"""
import glob
import sys
from pathlib import Path

import pandas as pd
import pyarrow.compute as pc
import pyarrow.parquet as pq

root, year, date = Path(sys.argv[1]).resolve(), int(sys.argv[2]), sys.argv[3]
out = root / f"outputs/tables/op_year_report_{year}_{date}.csv"
if out.exists():
    sys.exit(f"{out} exists; refusing to overwrite")
full = sorted(glob.glob(str(root / f"data/interim/op_{year}/full.parquet/*.parquet")))
cls = sorted(glob.glob(str(root / f"data/interim/op_class_{year}.parquet/*.parquet")))
assert full and cls, "Parquet missing"
size = sum(Path(f).stat().st_size for f in full)
schema = pq.ParquetFile(full[0]).schema_arrow
tbl = pa_t = pq.read_table(full, columns=["pay_date", "npi", "maker_id", "maker_name", "amount"])
n = tbl.num_rows
mm = pc.value_counts(pc.utf8_slice_codeunits(tbl["pay_date"], 0, 2)).to_pylist()
months = sorted((int(x["values"]), x["counts"]) for x in mm if x["values"] and x["values"].isdigit())
yrs = pc.value_counts(pc.utf8_slice_codeunits(tbl["pay_date"], 6, 10)).to_pylist()
nonnull_npi = n - tbl["npi"].null_count
rec = {"year": year, "parquet_rows": n, "parquet_bytes": size, "columns": len(schema.names),
       "months_present": ",".join(str(m) for m, _ in months), "n_months": len(months), "rows_by_month": ";".join(f"{m}:{c}" for m, c in months),
       "pay_date_years": ";".join(f"{x['values']}:{x['counts']}" for x in sorted(yrs, key=lambda x: str(x['values']))),
       "null_pay_date_rows": tbl["pay_date"].null_count, "npi_nonnull_rows": nonnull_npi, "npi_nonnull_share": round(nonnull_npi / n, 4),
       "distinct_maker_ids": pc.count_distinct(tbl["maker_id"]).as_py(), "distinct_maker_names": pc.count_distinct(tbl["maker_name"]).as_py(),
       "total_amount_usd": round(pc.sum(tbl["amount"]).as_py(), 2), "negative_amount_rows": int(pc.sum(pc.less(tbl["amount"], 0).cast("int64")).as_py() or 0)}
npis = set(pq.read_table(cls, columns=["npi"]).column("npi").drop_null().to_pylist())
d = pd.read_parquet(root / "data/analysis/doctor_class_year", columns=["npi", "year"])
d["year"] = d.year.astype(int)
cn = set(d[d.year == year].npi.astype(str))
rec.update({"partb_class_doctors": len(cn), "partb_class_doctors_with_payment": len(cn & {str(x) for x in npis}),
            "match_rate_to_partb": round(len(cn & {str(x) for x in npis}) / len(cn), 4) if cn else None})
pd.DataFrame([rec]).to_csv(out, index=False)
for k, v in rec.items():
    print(f"{k}: {v}")
