"""Share of nurse practitioners (NP), physician assistants (PA) and other non-physician clinicians among Part B class doctors, by year 2016-2024,
and the share of each group with no Open Payments row in the same year (descriptive; pandas only; run with `python -I`).
Class doctors = distinct NPIs in doctor_class_year_20261120_pb for the year; "no payment row" = NPI absent from payments_doctor_year_20261120_pb that year.
Group by the Part B provider-type text (max over classes; one type per doctor-year). Other non-physician = Certified Clinical Nurse Specialist
(the only other non-physician type in the data). Optometry is NOT counted as non-physician (optometrists were covered recipients earlier).
Writes a NEW aggregate CSV only (no NPIs). Usage: python -I scripts/20_nonphysician_share.py <project_root> <date>"""
import sys
from pathlib import Path
import pandas as pd

root, date = Path(sys.argv[1]).resolve(), sys.argv[2]
out = root / f"outputs/tables/nonphysician_share_by_year_{date}.csv"
if out.exists():
    sys.exit(f"{out} exists; refusing to overwrite")
A = root / "data/analysis"
d = pd.read_parquet(A / "doctor_class_year_20261120_pb", columns=["npi", "year", "specialty"])
d["npi"] = d.npi.astype(str); d["year"] = d.year.astype(int)
d = d.groupby(["npi", "year"]).specialty.max().reset_index()
p = pd.read_parquet(A / "payments_doctor_year_20261120_pb", columns=["npi", "year"])
ps = set(zip(p.npi.astype(str), p.year.astype(int)))
d["has_payment_row"] = [(n, y) in ps for n, y in zip(d.npi, d.year)]
grp = {"Nurse Practitioner": "nurse_practitioner", "Physician Assistant": "physician_assistant", "Certified Clinical Nurse Specialist": "other_nonphysician"}
d["group"] = d.specialty.map(grp).fillna("all_other_types")
rows = []
for y, g in d[d.year >= 2016].groupby("year"):
    tot = len(g)
    for k, x in list(g.groupby("group")) + [("all_nonphysician", g[g.group != "all_other_types"]), ("all_doctors", g)]:
        rows.append({"year": y, "group": k, "class_doctors": len(x), "share_of_class_doctors": len(x) / tot, "no_payment_row": int((~x.has_payment_row).sum()),
                     "unmatched_share_of_group": float((~x.has_payment_row).mean()) if len(x) else None})
r = pd.DataFrame(rows)
r.to_csv(out, index=False)
pd.set_option("display.width", 200)
for k in ("nurse_practitioner", "physician_assistant", "other_nonphysician", "all_nonphysician", "all_other_types", "all_doctors"):
    print(k); print(r[r.group == k].drop(columns="group").round(4).to_string(index=False))
