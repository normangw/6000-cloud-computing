"""Add the three 2022 ASP quarters (January, April, July 2022; direct CMS downloads) to asp_quarterly_20261120_pb_2019on as a NEW dated table, giving a continuous
2019Q1-2024Q4 series. Same parsing, flags and spread rule as scripts/14_asp21.py and 28_asp1920.py (header line found by its text; cp1252; flag_8pct = Notes contain
'8% of reference', flag_amp_based = 'amp-based', flag_lesser_of = 'lesser of'; spread = limit x 6/106, null where AMP-based; class and product type from lookup_class_codes).
Self-contained (pandas + pyarrow); run with `python -I` (downloaded, untrusted CSVs). Usage: python -I scripts/29_asp2022q1q3.py <project_root> <tag>"""
import csv, glob, json, sys
from pathlib import Path
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

root, tag = Path(sys.argv[1]).resolve(), sys.argv[2]
out = root / f"data/analysis/asp_quarterly_{tag}"
if out.exists():
    sys.exit(f"{out} exists; refusing to overwrite")
Q = {"january": "2022Q1", "april": "2022Q2", "july": "2022Q3"}
frames = []
for m, q in Q.items():
    f = glob.glob(str(root / f"raw/asp_extra/2022_{m}/unzipped/*508*.csv")); assert len(f) == 1, (m, f)
    rows = list(csv.reader(open(f[0], encoding="cp1252", errors="replace")))
    hi = [i for i, r in enumerate(rows) if r and r[0].strip() == "HCPCS Code"][0]
    x = pd.read_csv(f[0], skiprows=hi, encoding="cp1252", dtype=str)
    x = x.rename(columns={"HCPCS Code": "hcpcs", "Short Description": "short_desc", "HCPCS Code Dosage": "dosage", "Payment Limit": "payment_limit", "Notes": "notes_raw"})
    x = x[["hcpcs", "short_desc", "dosage", "payment_limit", "notes_raw"]].dropna(subset=["hcpcs"])
    x["hcpcs"] = x.hcpcs.str.strip(); x = x[x.hcpcs != ""]
    x["payment_limit"] = pd.to_numeric(x.payment_limit, errors="coerce"); x["quarter"] = q
    print(q, "header line", hi + 1, "columns", [c for c in rows[hi] if c][:11], "rows", len(x), "| duplicate hcpcs:", int(x.hcpcs.duplicated().sum()), "| null limit:", int(x.payment_limit.isna().sum()))
    frames.append(x)
a = pd.concat(frames, ignore_index=True)
n = a.notes_raw.fillna("").str.lower()
a["flag_8pct"] = n.str.contains("8% of reference"); a["flag_amp_based"] = n.str.contains("amp-based"); a["flag_lesser_of"] = n.str.contains("lesser of")
lk = pd.read_parquet(root / "data/analysis/lookup_class_codes")[["hcpcs", "drug_class", "product_type"]]
a = a.merge(lk, on="hcpcs", how="left")
a["spread_per_unit"] = a.payment_limit * 6 / 106; a.loc[a.flag_amp_based, "spread_per_unit"] = None
cols = ["hcpcs", "quarter", "payment_limit", "dosage", "notes_raw", "flag_8pct", "flag_amp_based", "flag_lesser_of", "spread_per_unit", "drug_class", "product_type"]
new = a[cols].astype({"payment_limit": "float64", "spread_per_unit": "float64"})
base = pd.read_parquet(root / "data/analysis/asp_quarterly_20261120_pb_2019on")
assert list(base.columns) == cols and not set(new.quarter) & set(base.quarter)
comb = pd.concat([new, base], ignore_index=True)[cols].sort_values(["quarter", "hcpcs"]).reset_index(drop=True)
assert not comb.duplicated(["hcpcs", "quarter"]).any()
out.mkdir(parents=True)
tbl = pa.Table.from_pandas(comb, preserve_index=False)
pq.write_table(tbl, out / "part-00000.parquet", compression="snappy")
(root / "data/analysis/schemas" / f"asp_quarterly_{tag}.json").write_text(json.dumps({"type": "struct", "fields": [{"name": f.name, "type": str(f.type)} for f in tbl.schema]}, indent=2))
print("\nwritten", out.name, "| rows", len(comb), "(base", len(base), "+ 2022Q1-Q3", len(new), ") | quarters", len(comb.quarter.unique()), sorted(comb.quarter.unique())[:3], "...", sorted(comb.quarter.unique())[-2:])
print("2022Q1-Q3: class-coded", int(new.drug_class.notna().sum()), "| 8%-flag", int(new.flag_8pct.sum()), "| AMP-based", int(new.flag_amp_based.sum()), "| lesser-of", int(new.flag_lesser_of.sum()), "| class codes per quarter", new[new.drug_class.notna()].groupby("quarter").hcpcs.nunique().to_dict())
print("originator codes per class-quarter (max):", int(comb[comb.product_type == "originator"].groupby(["drug_class", "quarter"]).hcpcs.nunique().max()))
