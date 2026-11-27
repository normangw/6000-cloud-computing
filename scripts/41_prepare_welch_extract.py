"""Aggregated extract for the Welch test by specialty group (spec_freeze_20261126.md, amendment A4-iv).
All at-risk physicians (billed the originator in 2019) in bevacizumab and rituximab, any specialty; one row per doctor-class with anonymous ids
(no NPI), written OUTSIDE the repository. Output: <outdir>/doctors_all.csv."""
import sys
import numpy as np, pandas as pd, pyarrow.dataset as ds
from pathlib import Path
out = Path(sys.argv[1]); A = Path("data/analysis"); L = 2020
NONPHYS = {"Nurse Practitioner", "Physician Assistant", "Certified Clinical Nurse Specialist"}; ONC = {"Hematology-Oncology", "Medical Oncology"}
rd = lambda p, c: ds.dataset(p, format="parquet", partitioning="hive").to_table(columns=c).to_pandas()
d = rd(A / "doctor_class_year_20261120_pb", ["npi", "drug_class", "year", "specialty", "units_originator", "units_biosimilar", "units_total"])
d["year"] = d.year.astype(int); d = d[d.drug_class.isin(["bevacizumab", "rituximab"])].copy()
d["spec"] = d.groupby(["npi", "drug_class"]).specialty.transform(lambda s: s.mode().iloc[0]); d = d[~d.spec.isin(NONPHYS)]
pc = rd(A / "payments_doctor_class_year_20261120_pb", ["npi", "year", "drug_class", "payments_from_originator_maker"]); pc["year"] = pc.year.astype(int)
rows = []
for c, x in d.groupby("drug_class"):
    risk = set(x[(x.year == L - 1) & (x.units_originator > 0)].npi); x = x[x.npi.isin(risk)]
    post = x[x.year >= L].groupby("npi").agg(post_bios=("units_biosimilar", "sum"), post_tot=("units_total", "sum"), post_years=("year", "nunique"))
    dd = x.drop_duplicates("npi").set_index("npi")[["spec"]].join(post).fillna({"post_bios": 0, "post_tot": 0, "post_years": 0})
    p = pc[(pc.drug_class == c) & (pc.year == 2019)].groupby("npi").payments_from_originator_maker.sum()
    dd["pay_orig_2019"] = p.reindex(dd.index).fillna(0); dd["drug_class"] = c
    dd["group"] = np.where(dd.spec.isin(ONC), "oncology", np.where(dd.spec == "Rheumatology", "rheumatology", np.where(dd.spec == "Ophthalmology", "ophthalmology", "other")))
    rows.append(dd.reset_index())
r = pd.concat(rows); rng = np.random.default_rng(20261127); u = r.npi.unique(); r["id"] = r.npi.map(dict(zip(u, rng.permutation(len(u)) + 1)))
r.drop(columns=["npi", "spec"]).to_csv(out / "doctors_all.csv", index=False)
print(r.groupby(["drug_class", "group"]).size().to_string())
