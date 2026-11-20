"""Design 1 sample filters, counts per class (descriptive; pandas only; `python -I`). Table: doctor_class_year_20261120_pb.
Window = outcome years 2016-2024 (rows with payments_prior_year_available). Launch year L = first year with at least 11 doctors billing a biosimilar code
(launch_year_class_summary_20261120.csv). Filters: (a) all class doctors with a billing row; (b) physicians only = drop Nurse Practitioner, Physician Assistant,
Certified Clinical Nurse Specialist (optometry kept on the physician side and reported separately); (c) at least 2 outcome years before L (2016..L-1) and 2 from L on
(post = t >= L, as in Post_ct); a stricter variant with post = t > L is reported too; (d) (b) and (c). A doctor is dropped by (b) if any of their rows in the class
has a non-physician type. Writes a NEW aggregate CSV (no NPIs). Usage: python -I scripts/22_sample_counts.py <project_root> <date>"""
import sys
from pathlib import Path
import pandas as pd

root, date = Path(sys.argv[1]).resolve(), sys.argv[2]
out = root / f"outputs/tables/sample_filters_{date}.csv"
if out.exists():
    sys.exit(f"{out} exists; refusing to overwrite")
d = pd.read_parquet(root / "data/analysis/doctor_class_year_20261120_pb", columns=["npi", "drug_class", "year", "specialty", "units_total", "payments_prior_year_available"])
d["year"] = d.year.astype(int); d["npi"] = d.npi.astype(str)
d = d[d.payments_prior_year_available & (d.year >= 2016)]
ls = pd.read_csv(root / "outputs/tables/launch_year_class_summary_20261120.csv")
print(ls.columns.tolist())
lcol = "first_biosimilar_in_partb(>=11 doctors)"
L = dict(zip(ls.iloc[:, 0], ls[lcol].astype(int)))
NONPHYS = {"Nurse Practitioner", "Physician Assistant", "Certified Clinical Nurse Specialist"}
rows = []
for c in ("bevacizumab", "rituximab", "trastuzumab"):
    x = d[d.drug_class == c]; l = L[c]
    nonp = set(x[x.specialty.isin(NONPHYS)].npi); opt = set(x[x.specialty == "Optometry"].npi)
    pre = x[x.year < l].groupby("npi").year.nunique(); post = x[x.year >= l].groupby("npi").year.nunique(); post_s = x[x.year > l].groupby("npi").year.nunique()
    okc = set(pre[pre >= 2].index) & set(post[post >= 2].index); okc_s = set(pre[pre >= 2].index) & set(post_s[post_s >= 2].index)
    allp = set(x.npi)
    steps = [("(a) all class doctors with a billing row", allp), ("(b) physicians only", allp - nonp), ("(b) of which optometry", (allp - nonp) & opt),
             ("(c) at least 2 outcome years before and 2 from launch year on", allp & okc), ("(d) both (b) and (c)", (allp - nonp) & okc),
             ("(c-strict) 2 before and 2 after the launch year (t > L)", allp & okc_s), ("(d-strict) (b) and (c-strict)", (allp - nonp) & okc_s),
             ("memo: non-physician (NP, PA, CNS) doctors", allp & nonp)]
    n_a, r_a = len(allp), len(x)
    for name, s in steps:
        r = int(x.npi.isin(s).sum())
        rows.append({"drug_class": c, "launch_year": l, "filter": name, "doctors": len(s), "doctor_class_year_rows": r, "share_of_a_doctors": len(s) / n_a, "share_of_a_rows": r / r_a})
r = pd.DataFrame(rows); r.to_csv(out, index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 70)
print(r.round(3).to_string(index=False))
