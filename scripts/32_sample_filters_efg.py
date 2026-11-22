"""Sample filters (e), (f), (g) for the planned exposure-gradient comparison (aggregates only; pandas; `python -I`; physicians only; nothing estimated).
Window: rows with t >= L_c (L_c = 2020 for bevacizumab, rituximab, trastuzumab). Table: doctor_class_year_20261120_pb. Physicians = all provider types except NP, PA, certified clinical nurse specialist.
(e) billed the class in L_c-1 and has at least 2 rows (outcome years) with t >= L_c; (f) the same with t strictly after L_c.
(g) proposed specialty restriction: bevacizumab = Hematology-Oncology + Medical Oncology; rituximab = two strata, oncology (same two) and rheumatology; other oncology-related specialties present are reported.
Exposure groups at the 2019 baseline (doctors billing the class in 2019): none = $0 from the originator maker in 2019, low / high = below / at or above the median positive 2019 payment of all physicians in the class.
Writes a NEW aggregate CSV. Usage: python -I scripts/32_sample_filters_efg.py <project_root> <date>"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd

root, date = Path(sys.argv[1]).resolve(), sys.argv[2]
T, A = root / "outputs/tables", root / "data/analysis"
out = T / f"sample_filters_efg_{date}.csv"
if out.exists():
    sys.exit(f"{out} exists; refusing to overwrite")
d = pd.read_parquet(A / "doctor_class_year_20261120_pb", columns=["npi", "drug_class", "year", "specialty", "payments_prior_year_available"])
d["npi"] = d.npi.astype(str); d["year"] = d.year.astype(int)
d = d[d.payments_prior_year_available & (d.year >= 2016) & ~d.specialty.isin({"Nurse Practitioner", "Physician Assistant", "Certified Clinical Nurse Specialist"})]
p = pd.read_parquet(A / "payments_doctor_class_year_20261120_pb", columns=["npi", "year", "drug_class", "payments_from_originator_maker"]); p["npi"] = p.npi.astype(str); p["year"] = p.year.astype(int)
L = 2020; rows = []
ONC = {"Hematology-Oncology", "Medical Oncology"}
for c in ("bevacizumab", "rituximab", "trastuzumab"):
    x = d[d.drug_class == c]; allp = set(x.npi)
    base = set(x[x.year == L - 1].npi)
    post = x[x.year >= L].groupby("npi").year.nunique(); post_s = x[x.year > L].groupby("npi").year.nunique()
    e = base & set(post[post >= 2].index); f = base & set(post_s[post_s >= 2].index)
    for lab, s in (("(a) all physicians with a billing row", allp), ("(e) billed in L-1 and at least 2 outcome years with t >= L", e), ("(f) billed in L-1 and at least 2 outcome years with t > L", f)):
        r = int(((x.year >= L) & x.npi.isin(s)).sum())
        rows.append({"class": c, "stratum": "all physicians", "filter": lab, "doctors": len(s), "rows_t_ge_L": r, "share_of_a_doctors": len(s) / len(allp), "none_2019": None, "low_2019": None, "high_2019": None})
    # (g)
    spec = x.groupby("npi").specialty.agg(lambda s: s.mode().iloc[0])
    pay = p[(p.drug_class == c) & (p.year == L - 1)].set_index("npi").payments_from_originator_maker
    b19 = x[x.year == L - 1][["npi"]].copy(); b19["pay"] = b19.npi.map(pay).fillna(0.0); med = b19[b19.pay > 0].pay.median()
    b19["grp"] = np.where(b19.pay == 0, "none", np.where(b19.pay < med, "low", "high")); gmap = b19.set_index("npi").grp
    strata = {"oncology (hematology-oncology + medical oncology)": spec[spec.isin(ONC)].index}
    if c == "rituximab":
        strata["rheumatology"] = spec[spec == "Rheumatology"].index
    for name, idx in strata.items():
        s = set(idx); g = gmap.reindex([n for n in idx if n in gmap.index]).value_counts()
        r = int(((x.year >= L) & x.npi.isin(s)).sum()); nd = len(s & set(x[x.year >= L].npi))
        rows.append({"class": c, "stratum": name, "filter": "(g) specialty restriction, rows with t >= L", "doctors": nd, "rows_t_ge_L": r, "share_of_a_doctors": nd / len(allp),
                     "none_2019": int(g.get("none", 0)), "low_2019": int(g.get("low", 0)), "high_2019": int(g.get("high", 0))})
    if c in ("bevacizumab", "rituximab"):
        other = spec[~spec.isin(ONC | ({"Rheumatology", "Ophthalmology"} if c == "rituximab" else {"Ophthalmology"}))]
        oth = other[other.str.contains("ncolog|Hematolog")].value_counts()
        print(c, "other oncology-related specialties present (doctors with any row):", oth.to_dict())
        rows.append({"class": c, "stratum": "other oncology-related specialties present", "filter": "memo", "doctors": int(oth.sum()), "rows_t_ge_L": None, "share_of_a_doctors": oth.sum() / len(allp), "none_2019": None, "low_2019": None, "high_2019": None})
        rows[-1]["stratum"] += " (" + "; ".join(f"{k}: {v}" for k, v in oth.items()) + ")"
r = pd.DataFrame(rows); r.to_csv(out, index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 90)
print(r.round(3).to_string(index=False))
