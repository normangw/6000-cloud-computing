"""Descriptive diagnostics for the planned-models section (aggregates only; no doctor identifiers; physicians only; nothing is estimated). pandas; `python -I`.
A. Bevacizumab and rituximab (launch 2020), doctors billing the class in 2019 (baseline year):
   (a) correlation of baseline exposure (2019 originator-maker payments) with baseline originator units (2019): Pearson on raw values and Spearman (rank), by class;
   (b) share with at least one post-launch year (2020-2024) with no row in our tables, and share with no row at all in 2020-2024, by exposure group (none = $0; low / high = below / at or above the
       median positive payment in that class); a missing row means the doctor did not bill the class that year or was suppressed (Part B hides provider-code rows under 11 beneficiaries);
   (c) share of the sample in each specialty by exposure group.
B. Within-doctor, across-manufacturer counts (all six classes; class-years with t >= L_c; E = prior-year payments from the originator maker m(c); m = Genentech for bevacizumab, rituximab, trastuzumab;
   Amgen for filgrastim, pegfilgrastim; Janssen for infliximab): doctors with class-years in classes of two (three) different makers, in any years and in the SAME year (the case a doctor-by-year effect needs),
   their doctor-class-year rows, doctors whose payment from some maker changes between consecutive years, doctors whose payment differs across makers within a doctor-year, by maker pair.
Physicians = every provider type except Nurse Practitioner, Physician Assistant, Certified Clinical Nurse Specialist (the other CMS non-physician types do not occur). Writes NEW CSVs.
Usage: python -I scripts/31_design_diagnostics.py <project_root> <date>"""
import sys
from itertools import combinations
from pathlib import Path
import numpy as np
import pandas as pd

root, date = Path(sys.argv[1]).resolve(), sys.argv[2]
T, A = root / "outputs/tables", root / "data/analysis"
o = {"diag": T / f"causal_concern_diagnostics_{date}.csv", "cnt": T / f"within_doctor_across_maker_counts_{date}.csv"}
for p in o.values():
    if p.exists():
        sys.exit(f"{p} exists; refusing to overwrite")
d = pd.read_parquet(A / "doctor_class_year_20261120_pb", columns=["npi", "drug_class", "year", "specialty", "units_originator", "payments_prior_year_from_originator_maker"])
d["npi"] = d.npi.astype(str); d["year"] = d.year.astype(int)
d = d[~d.specialty.isin({"Nurse Practitioner", "Physician Assistant", "Certified Clinical Nurse Specialist"})]
p = pd.read_parquet(A / "payments_doctor_class_year_20261120_pb", columns=["npi", "year", "drug_class", "payments_from_originator_maker"]); p["npi"] = p.npi.astype(str); p["year"] = p.year.astype(int)
rows = []
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200)
for c in ("bevacizumab", "rituximab"):
    b = d[(d.drug_class == c) & (d.year == 2019)][["npi", "specialty", "units_originator"]].copy()
    pay = p[(p.drug_class == c) & (p.year == 2019)].set_index("npi").payments_from_originator_maker
    b["pay2019"] = b.npi.map(pay).fillna(0.0)
    pos_med = b[b.pay2019 > 0].pay2019.median()
    b["group"] = np.where(b.pay2019 == 0, "none", np.where(b.pay2019 < pos_med, "low", "high"))
    pear = b.pay2019.corr(b.units_originator); spear = b.pay2019.corr(b.units_originator, method="spearman")
    pear_log = np.log1p(b.pay2019).corr(np.log1p(b.units_originator))
    rows.append({"drug_class": c, "item": "a_correlation", "group": "all", "n_doctors": len(b), "value": spear, "note": f"Spearman rank corr of 2019 payment with 2019 originator units; Pearson raw {pear:.3f}; Pearson on ln(1+x) {pear_log:.3f}; median positive payment ${pos_med:.2f}"})
    post = d[(d.drug_class == c) & d.year.between(2020, 2024)].groupby("npi").year.nunique()
    b["post_years_present"] = b.npi.map(post).fillna(0).astype(int)
    for g, x in list(b.groupby("group")) + [("all", b)]:
        rows.append({"drug_class": c, "item": "b_missing_post_rows", "group": g, "n_doctors": len(x), "value": float((x.post_years_present < 5).mean()),
                     "note": f"share with at least one of 2020-2024 missing; share with none of the five years present {float((x.post_years_present == 0).mean()):.3f}; mean years present {x.post_years_present.mean():.2f} of 5"})
    top = b.specialty.value_counts().head(6).index.tolist()
    for g, x in list(b.groupby("group")) + [("all", b)]:
        for s_ in top + ["all other"]:
            share = float(x.specialty.isin(top).pipe(lambda m: ~m).mean()) if s_ == "all other" else float((x.specialty == s_).mean())
            rows.append({"drug_class": c, "item": "c_specialty_share", "group": g, "n_doctors": len(x), "value": share, "note": s_})
dg = pd.DataFrame(rows); dg.to_csv(o["diag"], index=False)
print(dg[dg.item == "a_correlation"][["drug_class", "n_doctors", "value", "note"]].round(3).to_string(index=False))
print(dg[dg.item == "b_missing_post_rows"][["drug_class", "group", "n_doctors", "value", "note"]].round(3).to_string(index=False))
for c in ("bevacizumab", "rituximab"):
    print(c); print(dg[(dg.item == "c_specialty_share") & (dg.drug_class == c)].pivot(index="note", columns="group", values="value").round(3).loc[:, ["none", "low", "high", "all"]].to_string())
# ---- B
L = {"bevacizumab": 2020, "rituximab": 2020, "trastuzumab": 2020, "infliximab": 2018, "pegfilgrastim": 2018, "filgrastim": 2016}
M = {"bevacizumab": "Genentech", "rituximab": "Genentech", "trastuzumab": "Genentech", "filgrastim": "Amgen", "pegfilgrastim": "Amgen", "infliximab": "Janssen"}
s = d[d.apply(lambda r: r.year >= L[r.drug_class], axis=1)].copy(); s["maker"] = s.drug_class.map(M); s["E"] = s.payments_prior_year_from_originator_maker
assert s.E.notna().all()
dy = s.groupby(["npi", "year"]).maker.agg(lambda x: frozenset(x)).rename("makers").reset_index()
ever = s.groupby("npi").maker.agg(lambda x: frozenset(x))
ser = s.drop_duplicates(["npi", "maker", "year"]).groupby(["npi", "maker"]).E.nunique().reset_index()  # >1 value = payment from that maker changes between years
ser["varies"] = ser.E > 1
varies = ser.groupby("npi").varies.any()
dm = s.drop_duplicates(["npi", "maker", "year"]).groupby(["npi", "year"]).E.nunique().rename("n_distinct_E").reset_index()
dy = dy.merge(dm, on=["npi", "year"]); dy["n_makers"] = dy.makers.map(len); dy["E_differs_across_makers"] = dy.n_distinct_E > 1
res = []
M3 = ["Genentech", "Amgen", "Janssen"]
for label, need in [("any two makers", None), ("Genentech + Amgen", {"Genentech", "Amgen"}), ("Genentech + Janssen", {"Genentech", "Janssen"}), ("Amgen + Janssen", {"Amgen", "Janssen"}), ("all three makers", set(M3))]:
    if need is None:
        ev = ever[ever.map(len) >= 2].index; same = dy[dy.n_makers >= 2]
    else:
        ev = ever[ever.map(lambda m: need <= m)].index; same = dy[dy.makers.map(lambda m: need <= m)]
    sd = set(same.npi)
    rows_n = int(s.merge(same[["npi", "year"]], on=["npi", "year"]).shape[0]) if len(same) else 0
    res.append({"maker_set": label, "doctors_any_years": len(ev), "doctors_same_year": len(sd), "doctor_years_same_year": len(same), "doctor_class_year_rows_same_year": rows_n,
                "doctors_same_year_payment_varies_over_time": int(varies.reindex(list(sd)).fillna(False).sum()), "doctors_same_year_E_differs_across_makers": int(same[same.E_differs_across_makers].npi.nunique()),
                "doctors_with_both_variation_types": int(len(set(same[same.E_differs_across_makers].npi) & set(varies[varies].index)))})
r = pd.DataFrame(res); r.to_csv(o["cnt"], index=False)
tot = s.npi.nunique(); print("\nphysician doctors with any class-year t >= L_c:", tot, "| class-year rows:", len(s))
print(r.to_string(index=False))
