"""Prove that the 2026-11-20 rebuild left the existing values unchanged (descriptive; pandas + pyarrow only; run with `python -I`).
Compares data/analysis/<table>_20261120_pb with <table>_20261118_pb:
  * payments_doctor_year, payments_doctor_class_year: every row of years 2019-2024 (same keys, same values to 1e-6, same top_nature_of_payment)
  * doctor_class_year: outcome years 2020-2024 (units, shares, all prior-year payment columns, availability flag); 2016-2019 now filled; 2013-2015 still null
  * lookup_manufacturers: every old row exists in the new table with identical role, applicant, rule and partner flag
Writes a NEW file outputs/tables/diff_proof_<date>.csv. Usage: python -I scripts/17_diff_old_new.py <project_root> <old_tag> <new_tag> <date>"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

root, old_tag, new_tag, date = Path(sys.argv[1]).resolve(), sys.argv[2], sys.argv[3], sys.argv[4]
A = root / "data/analysis"
out = root / f"outputs/tables/diff_proof_{date}.csv"
if out.exists():
    sys.exit(f"{out} exists; refusing to overwrite")
res = []


def add(table, scope, n_old, n_new, mismatches, note):
    res.append({"table": table, "scope": scope, "rows_old": n_old, "rows_new": n_new, "mismatching_rows_or_cells": mismatches, "result": "IDENTICAL" if mismatches == 0 else "DIFFERENT", "note": note})


def cmp_frames(o, n, key, cols, tol=1e-6):
    m = o.merge(n, on=key, how="outer", suffixes=("_o", "_n"), indicator=True)
    only = int((m["_merge"] != "both").sum())
    b = m[m["_merge"] == "both"]
    bad = 0
    for c in cols:
        x, y = b[c + "_o"], b[c + "_n"]
        if pd.api.types.is_numeric_dtype(x) and pd.api.types.is_numeric_dtype(y) and not pd.api.types.is_bool_dtype(x) and not pd.api.types.is_bool_dtype(y):
            d = ~((x.isna() & y.isna()) | ((x - y).abs() <= tol))
        else:
            d = ~((x.isna() & y.isna()) | (x.astype(object) == y.astype(object)))
        bad += int(d.sum())
    return only, bad


# payments_doctor_year
o = pd.read_parquet(A / f"payments_doctor_year_{old_tag}"); n = pd.read_parquet(A / f"payments_doctor_year_{new_tag}")
for d in (o, n):
    d["npi"] = d.npi.astype(str); d["year"] = d.year.astype(int)
cols = [c for c in o.columns if c not in ("npi", "year")]
o19, n19 = o[o.year >= 2019], n[n.year >= 2019]
only, bad = cmp_frames(o19, n19, ["npi", "year"], cols)
add("payments_doctor_year", "years 2019-2024, all columns", len(o19), len(n19), only + bad, f"rows present in only one table: {only}; differing cells: {bad}")
print(f"payments_doctor_year: old {len(o):,} rows (years {sorted(o.year.unique())[0]}-{sorted(o.year.unique())[-1]}), new {len(n):,} rows (years {sorted(n.year.unique())[0]}-{sorted(n.year.unique())[-1]}); 2019-2024 rows old {len(o19):,} new {len(n19):,}; mismatches {only + bad}")
print("  new rows by year:", n.groupby("year").size().to_dict())
# payments_doctor_class_year
o = pd.read_parquet(A / f"payments_doctor_class_year_{old_tag}"); n = pd.read_parquet(A / f"payments_doctor_class_year_{new_tag}")
for d in (o, n):
    d["npi"] = d.npi.astype(str); d["year"] = d.year.astype(int)
cols = [c for c in o.columns if c not in ("npi", "year", "drug_class")]
o19, n19 = o[o.year >= 2019], n[n.year >= 2019]
only, bad = cmp_frames(o19, n19, ["npi", "year", "drug_class"], cols)
add("payments_doctor_class_year", "years 2019-2024, all columns", len(o19), len(n19), only + bad, f"rows in only one table: {only}; differing cells: {bad}")
print(f"payments_doctor_class_year 2019-2024: old {len(o19):,} new {len(n19):,} mismatches {only + bad}")
# doctor_class_year
o = pd.read_parquet(A / f"doctor_class_year_{old_tag}"); n = pd.read_parquet(A / f"doctor_class_year_{new_tag}")
for d in (o, n):
    d["npi"] = d.npi.astype(str); d["year"] = d.year.astype(int)
cols = [c for c in o.columns if c not in ("npi", "year", "drug_class") and not c.endswith("_incl_partners") or c.endswith("_incl_partners")]
cols = [c for c in cols if c in n.columns]
o20, n20 = o[o.year >= 2020], n[n.year >= 2020]
only, bad = cmp_frames(o20, n20, ["npi", "drug_class", "year"], cols)
add("doctor_class_year", "outcome years 2020-2024, all columns incl. prior-year payments", len(o20), len(n20), only + bad, f"rows in only one table: {only}; differing cells: {bad}")
print(f"doctor_class_year 2020-2024: old {len(o20):,} new {len(n20):,} mismatches {only + bad}")
ub = [c for c in o.columns if c.startswith("units_") or c in ("biosimilar_share", "spend_estimate", "n_benes_total")]
only2, bad2 = cmp_frames(o[o.year < 2020], n[n.year < 2020], ["npi", "drug_class", "year"], ub)
add("doctor_class_year", "outcome years 2013-2019, units/shares/spend only (payment columns are meant to change)", int((o.year < 2020).sum()), int((n.year < 2020).sum()), only2 + bad2, f"rows in only one table: {only2}; differing cells: {bad2}")
print(f"doctor_class_year 2013-2019 units/shares: mismatches {only2 + bad2}")
av = n.groupby("year").payments_prior_year_available.mean().round(3).to_dict(); ov = o.groupby("year").payments_prior_year_available.mean().round(3).to_dict()
print("prior-year availability share by outcome year, old:", ov); print("                                              new:", av)
tot_null = n.groupby("year").payments_prior_year_total.apply(lambda s: round(s.isna().mean(), 3)).to_dict(); print("null share of payments_prior_year_total, new:", tot_null)
# lookup
o = pd.read_parquet(A / f"lookup_manufacturers_{old_tag}"); n = pd.read_parquet(A / f"lookup_manufacturers_{new_tag}")
key = ["maker_id", "drug_class"]
m = o.merge(n, on=key, how="left", suffixes=("_o", "_n"), indicator=True)
miss = int((m["_merge"] != "both").sum())
eq = lambda x, y: (x.isna() & y.isna()) | (x.astype(object) == y.astype(object))
chg = sum(int((~eq(m[c + "_o"], m[c + "_n"])).sum()) for c in ("role", "pb_applicant", "match_rule", "partner_added", "source", "pb_brands", "pb_bla_numbers", "pb_licensure"))
names = int((~eq(m["maker_name_o"], m["maker_name_n"])).sum())
add("lookup_manufacturers", "every old row (maker_id x drug_class)", len(o), len(n), miss + chg, f"old rows missing in new: {miss}; changed role/applicant/brands/BLA/licensure/rule/partner flag/source: {chg}; display spelling of maker_name differs in {names} rows (most frequent spelling shifts with more years); new-only rows: {len(n) - (len(o) - miss)}")
print(f"lookup: old {len(o)} rows, new {len(n)} rows; old rows missing {miss}; changed rule fields {chg}; maker_name spelling differs {names}; new-only rows {len(n) - (len(o) - miss)}")
nw = n.merge(o[key], on=key, how="left", indicator=True); nw = nw[nw["_merge"] == "left_only"]
rc = [c for c in n.columns if c.startswith("op_rows")][0]
print("new-only lookup rows:", nw[["maker_name", "drug_class", "role", "match_rule", "partner_added", rc]].to_string(index=False) if len(nw) else "none")
pd.DataFrame(res).to_csv(out, index=False)
print("\n" + pd.DataFrame(res)[["table", "scope", "rows_old", "rows_new", "mismatching_rows_or_cells", "result"]].to_string(index=False))
