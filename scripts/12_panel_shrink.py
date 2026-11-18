"""Doctor panel shrink (descriptive, no tests). Reads the Part B class-code pulls (raw/partb_api) and data/analysis/lookup_class_codes.
Self-contained (pandas + pyarrow) so it can run with `python -I` from another directory. Writes NEW files (never overwrites):
outputs/tables/panel_shrink_by_class_year_<date>.csv, panel_lifecycle_by_class_<date>.csv, panel_exit_cohorts_<date>.csv
Usage: python -I scripts/12_panel_shrink.py <project_root> <date>"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

root, date = Path(sys.argv[1]).resolve(), sys.argv[2]
T = root / "outputs/tables"
outs = {k: T / f"panel_{k}_{date}.csv" for k in ("shrink_by_class_year", "lifecycle_by_class", "exit_cohorts")}
for p in outs.values():
    if p.exists():
        sys.exit(f"{p} exists; refusing to overwrite")
lk = pd.read_parquet(root / "data/analysis/lookup_class_codes")[["hcpcs", "drug_class", "unit_multiplier"]]
parts = []
for y in range(2013, 2025):
    r = pd.read_parquet(root / f"raw/partb_api/partb_class_{y}.parquet", columns=["Rndrng_NPI", "Rndrng_Prvdr_Ent_Cd", "HCPCS_Cd", "Tot_Benes", "Tot_Srvcs"])
    r["year"] = y
    parts.append(r)
d = pd.concat(parts)
d = d[(d.Rndrng_Prvdr_Ent_Cd == "I") & ~d.HCPCS_Cd.str.match(r"^9[01]")].merge(lk, left_on="HCPCS_Cd", right_on="hcpcs")
d["npi"] = d.Rndrng_NPI.astype(str)
d["benes"] = pd.to_numeric(d.Tot_Benes, errors="coerce")
d["units"] = pd.to_numeric(d.Tot_Srvcs, errors="coerce") * d.unit_multiplier
print("rows after filters:", len(d), "| min Tot_Benes in file:", d.benes.min(), "| null benes:", int(d.benes.isna().sum()))

# ---- per class-year (plus ALL = any class)
def by_year(x, label):
    out = []
    for y, g in x.groupby("year"):
        dy = g.groupby("npi").agg(maxb=("benes", "max"), ncodes=("hcpcs", "nunique"))
        out.append({"drug_class": label, "year": y, "doctors": g.npi.nunique(), "rows": len(g),
                    "share_rows_benes_lt20": round((g.benes < 20).mean(), 4), "share_rows_benes_11_14": round(((g.benes >= 11) & (g.benes <= 14)).mean(), 4),
                    "share_units_in_rows_lt20": round(g.units[g.benes < 20].sum() / g.units.sum(), 4),
                    "share_doctors_with_all_rows_lt20": round((dy.maxb < 20).mean(), 4),
                    "mean_codes_per_doctor": round(dy.ncodes.mean(), 3), "share_doctors_2plus_codes": round((dy.ncodes >= 2).mean(), 4),
                    "units_total": round(g.units.sum()), "units_per_doctor": round(g.units.sum() / g.npi.nunique()),
                    "benes_per_row_median": float(g.benes.median())})
    return out
shr = pd.DataFrame(sum([by_year(g, c) for c, g in d.groupby("drug_class")], []) + by_year(d, "ALL"))
shr.to_csv(outs["shrink_by_class_year"], index=False)

# ---- lifecycle per (npi, class): first/last year, gaps; exit and skip cohorts
life_rows, coh_rows = [], []
for cls, g in list(d.groupby("drug_class")) + [("ALL", d)]:
    ys = g.groupby("npi").year.agg(lambda s: sorted(set(s)))
    first = ys.map(min); last = ys.map(max); n = ys.map(len); gaps = (last - first + 1) - n
    cont = last == 2024
    cat = np.select([cont & (gaps == 0), cont & (gaps > 0), ~cont & (gaps == 0), ~cont & (gaps > 0)],
                    ["present_2024_no_gap", "present_2024_after_skip", "gone_by_2024_no_skip", "gone_by_2024_after_skip"], default="")
    vc = pd.Series(cat).value_counts()
    tot = len(ys)
    life_rows.append({"drug_class": cls, "doctors_ever": tot, **{k: int(vc.get(k, 0)) for k in ["present_2024_no_gap", "present_2024_after_skip", "gone_by_2024_no_skip", "gone_by_2024_after_skip"]},
                      "share_ever_skipped_a_year": round((gaps > 0).mean(), 4), "share_gone_by_2024": round((~cont).mean(), 4),
                      "share_single_year_only": round((n == 1).mean(), 4), "median_years_present": float(n.median()),
                      "share_gone_whose_last_year_is_2023": round(((last == 2023)).sum() / max((~cont).sum(), 1), 4)})
    sets = ys.map(set)
    maxb_by = g.groupby(["npi", "year"]).benes.max()
    for y in range(2013, 2025):
        present = {k for k, s in sets.items() if y in s}
        leavers = {k for k in present if last[k] == y and y < 2024}
        stayers = present - leavers
        skip_now = {k for k, s in sets.items() if (y - 1) in s and (y + 1) in s and y not in s}
        lb = np.array([maxb_by.get((k, y), np.nan) for k in leavers]); sb = np.array([maxb_by.get((k, y), np.nan) for k in stayers])
        coh_rows.append({"drug_class": cls, "year": y, "doctors": len(present), "new_doctors": int(sum(1 for k in present if first[k] == y and y > 2013)),
                         "last_year_here_never_return_as_of_2024": len(leavers), "skip_this_year_then_return": len(skip_now),
                         "share_leavers_with_all_rows_lt20_in_last_year": round(float(np.nanmean(lb < 20)), 4) if len(lb) else None,
                         "share_stayers_with_all_rows_lt20_same_year": round(float(np.nanmean(sb < 20)), 4) if len(sb) else None})
life = pd.DataFrame(life_rows); coh = pd.DataFrame(coh_rows)
life.to_csv(outs["lifecycle_by_class"], index=False); coh.to_csv(outs["exit_cohorts"], index=False)

pd.set_option("display.width", 250); pd.set_option("display.max_rows", 300); pd.set_option("display.max_columns", 30)
print("\n=== ALL classes by year"); print(shr[shr.drug_class == "ALL"].drop(columns=["drug_class"]).to_string(index=False))
print("\n=== doctors by class and year"); print(shr.pivot(index="year", columns="drug_class", values="doctors").to_string())
print("\n=== share of rows with Tot_Benes < 20, by class and year"); print(shr.pivot(index="year", columns="drug_class", values="share_rows_benes_lt20").to_string())
print("\n=== mean billing codes per doctor-year"); print(shr.pivot(index="year", columns="drug_class", values="mean_codes_per_doctor").to_string())
print("\n=== units per doctor"); print(shr.pivot(index="year", columns="drug_class", values="units_per_doctor").to_string())
print("\n=== lifecycle"); print(life.to_string(index=False))
print("\n=== exit/skip cohorts (ALL)"); print(coh[coh.drug_class == "ALL"].drop(columns=["drug_class"]).to_string(index=False))
