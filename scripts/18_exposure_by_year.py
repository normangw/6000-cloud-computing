"""Prior-year exposure by class and outcome year (descriptive; pandas only, `python -I`).
For each class and outcome year with a prior Open Payments year: class rows (doctor-class-year rows with the prior-year file available),
doctors with exposure (nonzero prior-year payments from the originator side), share nonzero; plus the class unit-weighted biosimilar share.
Writes a NEW file outputs/tables/exposure_by_class_year_<date>.csv. Usage: python -I scripts/18_exposure_by_year.py <project_root> <table_folder> <date>"""
import sys
from pathlib import Path

import pandas as pd

root, tab, date = Path(sys.argv[1]).resolve(), sys.argv[2], sys.argv[3]
out = root / f"outputs/tables/exposure_by_class_year_{date}.csv"
if out.exists():
    sys.exit(f"{out} exists; refusing to overwrite")
d = pd.read_parquet(root / "data/analysis" / tab)
d["year"] = d.year.astype(int)
P = "payments_prior_year_from_originator_maker"
c = d[d.payments_prior_year_available].copy()
rows = []
for (cls, y), g in c.groupby(["drug_class", "year"]):
    nz = g[g[P] > 0]
    gu = g[g.units_total > 0]
    rows.append({"drug_class": cls, "outcome_year": y, "class_rows": len(g), "doctors_with_exposure": nz.npi.nunique(), "share_nonzero": round(len(nz) / len(g), 4),
                 "unit_weighted_biosimilar_share": round(gu.units_biosimilar.sum() / gu.units_total.sum(), 4) if len(gu) else None,
                 "mean_doctor_biosimilar_share": round(gu.biosimilar_share.mean(), 4) if len(gu) else None})
r = pd.DataFrame(rows).sort_values(["drug_class", "outcome_year"])
r.to_csv(out, index=False)
pd.set_option("display.width", 250)
print("outcome years covered:", sorted(r.outcome_year.unique()))
for col, title in (("share_nonzero", "SHARE of class rows with nonzero prior-year originator-side payments"), ("doctors_with_exposure", "DOCTORS with exposure (nonzero prior-year originator-side payments)"),
                   ("class_rows", "CLASS ROWS (doctor-class-year rows with the prior-year file available)"), ("unit_weighted_biosimilar_share", "UNIT-WEIGHTED biosimilar share (all doctors)")):
    print("\n== " + title); print(r.pivot(index="drug_class", columns="outcome_year", values=col).to_string())
