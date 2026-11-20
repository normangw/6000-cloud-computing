"""Add the four 2021 ASP quarters (pre-IRA baseline) to asp_quarterly as a NEW dated table; the original table is untouched.
Same parsing as scripts/build_asp.py (header on line 9, cp1252, strings -> numeric payment limit) and the same flag/spread logic as
src/opan/build_tables.asp_quarterly: flag_8pct = Notes contain '8% of reference', flag_amp_based = 'amp-based', flag_lesser_of = 'lesser of',
spread_per_unit = payment_limit x 6/106 (null where AMP-based), drug_class and product_type from lookup_class_codes.
Self-contained (pandas + pyarrow) so it can run with `python -I` from another directory (the CSVs are downloaded, untrusted data).
Usage: python -I scripts/14_asp21.py <project_root> <tag>   (writes data/analysis/asp_quarterly_<tag>/ ; refuses to overwrite)"""
import glob
import json
import sys
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

root, tag = Path(sys.argv[1]).resolve(), sys.argv[2]
out = root / f"data/analysis/asp_quarterly_{tag}"
if out.exists():
    sys.exit(f"{out} exists; refusing to overwrite")
Q = {"january": "2021Q1", "april": "2021Q2", "july": "2021Q3", "october": "2021Q4"}
frames = []
for m, q in Q.items():
    f = glob.glob(str(root / f"raw/asp_extra/2021_{m}/unzipped/*508*.csv"))
    assert len(f) == 1, (m, f)
    d = pd.read_csv(f[0], skiprows=8, encoding="cp1252", dtype=str)
    d = d.rename(columns={"HCPCS Code": "hcpcs", "Short Description": "short_desc", "HCPCS Code Dosage": "dosage", "Payment Limit": "payment_limit", "Notes": "notes_raw"})
    d = d[["hcpcs", "short_desc", "dosage", "payment_limit", "notes_raw"]].dropna(subset=["hcpcs"])
    d["payment_limit"] = pd.to_numeric(d["payment_limit"], errors="coerce")
    d["quarter"] = q
    d["hcpcs"] = d["hcpcs"].str.strip()
    print(q, "rows", len(d), "| duplicate hcpcs in quarter:", int(d.hcpcs.duplicated().sum()), "| null payment limit:", int(d.payment_limit.isna().sum()))
    frames.append(d)
a = pd.concat(frames, ignore_index=True)
n = a.notes_raw.fillna("").str.lower()
a["flag_8pct"] = n.str.contains("8% of reference")
a["flag_amp_based"] = n.str.contains("amp-based")
a["flag_lesser_of"] = n.str.contains("lesser of")
lk = pd.read_parquet(root / "data/analysis/lookup_class_codes")[["hcpcs", "drug_class", "product_type"]]
a = a.merge(lk, on="hcpcs", how="left")
a["spread_per_unit"] = a.payment_limit * 6 / 106
a.loc[a.flag_amp_based, "spread_per_unit"] = None
cols = ["hcpcs", "quarter", "payment_limit", "dosage", "notes_raw", "flag_8pct", "flag_amp_based", "flag_lesser_of", "spread_per_unit", "drug_class", "product_type"]
new = a[cols].astype({"payment_limit": "float64", "spread_per_unit": "float64"})
old = pd.read_parquet(root / "data/analysis/asp_quarterly")
assert list(old.columns) == cols, "schema of the original table changed"
assert not set(new.quarter) & set(old.quarter), "overlapping quarters"
comb = pd.concat([new, old], ignore_index=True)[cols]
comb = comb.sort_values(["quarter", "hcpcs"]).reset_index(drop=True)
out.mkdir(parents=True)
tbl = pa.Table.from_pandas(comb, preserve_index=False)
pq.write_table(tbl, out / "part-00000.parquet", compression="snappy")
(root / "data/analysis/schemas" / f"asp_quarterly_{tag}.json").write_text(json.dumps({"type": "struct", "fields": [{"name": f.name, "type": str(f.type)} for f in tbl.schema]}, indent=2))
print("\nwritten", out.name, "| rows", len(comb), "(original", len(old), "+ 2021", len(new), ") | quarters", sorted(comb.quarter.unique()))
print("2021 rows: class-coded", int(new.drug_class.notna().sum()), "| 8%-flag", int(new.flag_8pct.sum()), "| AMP-based", int(new.flag_amp_based.sum()), "| lesser-of", int(new.flag_lesser_of.sum()))
print(new[new.drug_class.notna()].groupby(["quarter"]).hcpcs.nunique().to_dict(), "class codes per 2021 quarter")
