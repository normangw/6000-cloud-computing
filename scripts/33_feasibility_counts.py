"""Feasibility counts for the planned designs A, B, D, E (aggregates only; no identifiers; physicians only; nothing estimated). pandas; `python -I`.
Thresholds were written into docs/final_report.qmd (then named docs/eda_onepager.qmd) and committed BEFORE this script was run. Sample: physicians (not NP, PA, certified clinical nurse specialist), class-years with t >= L_c
(L = 2020 bevacizumab, rituximab, trastuzumab; 2018 infliximab, pegfilgrastim; 2016 filgrastim); filter (g) applied to bevacizumab (Hematology-Oncology + Medical Oncology) and rituximab
(those two + Rheumatology); other classes all physicians. E = ln(1 + prior-year dollars from the originator maker m(c)); Y = biosimilar share of class units.
Makers: Genentech (bevacizumab, rituximab, trastuzumab), Amgen (filgrastim, pegfilgrastim), Janssen (infliximab). Writes NEW CSVs. Usage: python -I scripts/33_feasibility_counts.py <project_root> <date>"""
import glob, sys
from itertools import combinations
from pathlib import Path
import numpy as np
import pandas as pd

root, date = Path(sys.argv[1]).resolve(), sys.argv[2]
T, A, I = root / "outputs/tables", root / "data/analysis", root / "data/interim"
OUT = {k: T / f"feasibility_{k}_{date}.csv" for k in ("A", "B", "D", "E")}
for p in OUT.values():
    if p.exists():
        sys.exit(f"{p} exists; refusing to overwrite")
L = {"bevacizumab": 2020, "rituximab": 2020, "trastuzumab": 2020, "infliximab": 2018, "pegfilgrastim": 2018, "filgrastim": 2016}
M = {"bevacizumab": "Genentech", "rituximab": "Genentech", "trastuzumab": "Genentech", "filgrastim": "Amgen", "pegfilgrastim": "Amgen", "infliximab": "Janssen"}
ONC = {"Hematology-Oncology", "Medical Oncology"}
cy = pd.read_csv(T / "03_class_year_summary.csv"); sh24 = cy[cy.year == 2024].set_index("drug_class").biosimilar_share.to_dict()
d = pd.read_parquet(A / "doctor_class_year_20261120_pb", columns=["npi", "drug_class", "year", "specialty", "units_originator", "units_biosimilar", "units_total", "biosimilar_share", "payments_prior_year_from_originator_maker", "payments_prior_year_available"])
d["npi"] = d.npi.astype(str); d["year"] = d.year.astype(int)
d = d[~d.specialty.isin({"Nurse Practitioner", "Physician Assistant", "Certified Clinical Nurse Specialist"}) & d.payments_prior_year_available & (d.year >= 2016)]
pay = pd.read_parquet(A / "payments_doctor_class_year_20261120_pb", columns=["npi", "year", "drug_class", "payments_from_originator_maker"]); pay["npi"] = pay.npi.astype(str); pay["year"] = pay.year.astype(int)
spec_mode = d.groupby(["npi", "drug_class"]).specialty.agg(lambda s: s.mode().iloc[0]).rename("spec").reset_index()
d = d.merge(spec_mode, on=["npi", "drug_class"])
keep = ((d.drug_class == "bevacizumab") & d.spec.isin(ONC)) | ((d.drug_class == "rituximab") & (d.spec.isin(ONC) | (d.spec == "Rheumatology"))) | ~d.drug_class.isin(["bevacizumab", "rituximab"])
d = d[keep].copy(); d["maker"] = d.drug_class.map(M)
s = d[d.apply(lambda r: r.year >= L[r.drug_class], axis=1)].copy()
s["E"] = np.log1p(s.payments_prior_year_from_originator_maker); s["Y"] = s.biosimilar_share
s = s.dropna(subset=["Y"])
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200)
# ================= A
def within_share(x, col):
    tot = ((x[col] - x[col].mean()) ** 2).sum()
    g = x.groupby(["npi", "year"])[col]; w = ((x[col] - g.transform("mean")) ** 2).sum()
    return float(w / tot) if tot > 0 else np.nan
dyk = s.groupby(["npi", "year"]); s["n_cls"] = dyk.drug_class.transform("nunique"); s["n_mk"] = dyk.maker.transform("nunique")
rowsA = []
for lab, x in (("all rows", s), ("doctor-years with at least 2 classes", s[s.n_cls >= 2]), ("doctor-years with at least 2 makers", s[s.n_mk >= 2])):
    rowsA.append({"item": "A(i) share of variance within doctor-year", "subset": lab, "rows": len(x), "E": within_share(x, "E"), "Y": within_share(x, "Y")})
mm = s[s.n_mk >= 2]
g = mm.groupby(["npi", "year"]).E
sdE = mm.groupby(["npi", "year"]).E.std(ddof=0); differs = (g.max() - g.min()) > 0
rowsA.append({"item": "A(ii) doctor-years with at least 2 makers", "subset": "count", "rows": int(len(sdE)), "E": float(sdE.mean()), "Y": float(differs.mean())})
print("A(ii): doctor-years", len(sdE), "| mean within-doctor-year SD of E", round(float(sdE.mean()), 3), "| median", round(float(sdE.median()), 3), "| share with E differing across classes", round(float(differs.mean()), 3))
def pair_counts(sub, label, use_base=False, classpairs=None):
    res = {}
    for pr in list(combinations(["Genentech", "Amgen", "Janssen"], 2)) + [("ANY",)]:
        docs = set()
        for (npi, yr), g in sub.groupby(["npi", "year"]):
            if len(pr) == 2 and not set(pr) <= set(g.maker): continue
            if len(pr) == 1 and g.maker.nunique() < 2: continue
            g2 = g[g.maker.isin(pr)] if len(pr) == 2 else g
            ev, yv = (g2.Ebase if use_base else g2.E).values, g2.Y.values; cl = g2.drug_class.values; mk = g2.maker.values
            for i in range(len(g2)):
                for j in range(i + 1, len(g2)):
                    if mk[i] == mk[j]: continue
                    if classpairs is not None and abs(sh24[cl[i]] - sh24[cl[j]]) >= 0.3: continue
                    if ev[i] != ev[j] and yv[i] != yv[j]: docs.add(npi); break
                else: continue
                break
        res["+".join(pr)] = len(docs)
    return res
# baseline-fixed exposure (v)
bl = pay[["npi", "year", "drug_class", "payments_from_originator_maker"]].copy(); bl["bl_year"] = bl.year + 1
bl = bl[bl.bl_year == bl.drug_class.map(L)][["npi", "drug_class", "payments_from_originator_maker"]].rename(columns={"payments_from_originator_maker": "pbase"})
s = s.merge(bl, on=["npi", "drug_class"], how="left"); assert not s.duplicated(["npi", "drug_class", "year"]).any(); s["pbase"] = s.pbase.fillna(0.0); s["Ebase"] = np.log1p(s.pbase)
sA = s[s.n_mk >= 2]
cA = pair_counts(sA, "time-varying")
cA4 = pair_counts(sA, "comparable maturity", classpairs=True)
cA5 = pair_counts(sA, "baseline-fixed", use_base=True)
print("A(iii) doctors with within-doctor-year variation in both E and Y (time-varying E):", cA)
print("A(iv) same, class pairs with 2024 biosimilar shares within 0.3:", cA4, "| class shares 2024:", {k: round(v, 3) for k, v in sh24.items()})
print("A(v) baseline-fixed exposure (cross-class variation only):", cA5)
for k, v in cA.items(): rowsA.append({"item": "A(iii) doctors with variation in both E and Y", "subset": k, "rows": v, "E": None, "Y": None})
for k, v in cA4.items(): rowsA.append({"item": "A(iv) same, class pairs within 0.3 in 2024 biosimilar share", "subset": k, "rows": v, "E": None, "Y": None})
for k, v in cA5.items(): rowsA.append({"item": "A(v) baseline-fixed exposure, both variations", "subset": k, "rows": v, "E": None, "Y": None})
rA = pd.DataFrame(rowsA); rA.to_csv(OUT["A"], index=False); print(rA[rA.item.str.startswith("A(i)")].round(3).to_string(index=False))
# ================= B
def sgroup(sp):
    return "oncology (hem-onc, med onc, other oncology, hematology)" if (sp in ONC or "ncolog" in sp or sp == "Hematology") else ("ophthalmology" if sp == "Ophthalmology" else ("rheumatology" if sp == "Rheumatology" else "other"))
rowsB = []; first_rows = []
full = pd.read_parquet(A / "doctor_class_year_20261120_pb", columns=["npi", "drug_class", "year", "specialty", "units_originator", "units_biosimilar", "biosimilar_share"]); full["npi"] = full.npi.astype(str); full["year"] = full.year.astype(int)
full = full[~full.specialty.isin({"Nurse Practitioner", "Physician Assistant", "Certified Clinical Nurse Specialist"})]
sm = full.groupby(["npi", "drug_class"]).specialty.agg(lambda x: x.mode().iloc[0]).rename("spec").reset_index(); full = full.merge(sm, on=["npi", "drug_class"]); full["grp"] = full.spec.map(sgroup)
for c in L:
    x = full[full.drug_class == c]; l = L[c]
    for gtag in (["all physicians", "filter g"] if c in ("bevacizumab", "rituximab") else ["all physicians"]):
        xx = x if gtag == "all physicians" else x[(x.spec.isin(ONC)) | ((c == "rituximab") & (x.spec == "Rheumatology"))]
        risk = set(xx[(xx.year == l - 1) & (xx.units_originator > 0)].npi)
        post = xx[(xx.year >= l) & xx.npi.isin(risk)]
        e1 = post[post.biosimilar_share >= 0.5].groupby("npi").year.min()   # 50%-of-class-units definition
        e2 = post[post.units_biosimilar > 0].groupby("npi").year.min()      # first observed biosimilar row
        for lab, e in (("50% of class units", e1), ("first observed biosimilar row", e2)):
            byyr = e.value_counts().sort_index().to_dict()
            rowsB.append({"class": c, "sample": gtag, "launch_cohort": l, "definition": lab, "at_risk_doctors": len(risk), "events": int(len(e)), "right_censored_share": 1 - len(e) / len(risk) if risk else np.nan, "events_by_year": str(byyr)})
        grp = xx[xx.npi.isin(risk)].drop_duplicates("npi").set_index("npi").grp
        for gname in sorted(grp.unique()):
            ids = set(grp[grp == gname].index)
            for lab, e in (("50% of class units", e1), ("first observed biosimilar row", e2)):
                rowsB.append({"class": c, "sample": gtag + " / specialty group", "launch_cohort": l, "definition": lab + " | " + gname, "at_risk_doctors": len(ids), "events": int(e.index.isin(ids).sum()), "right_censored_share": 1 - e.index.isin(ids).sum() / len(ids), "events_by_year": ""})
        first_rows.append((c, gtag, l, risk, e2))
rB = pd.DataFrame(rowsB)
# (iii) beneficiaries on the first observed biosimilar row
lk = pd.read_parquet(A / "lookup_class_codes")[["hcpcs", "drug_class", "product_type"]]
pb = pd.concat([pd.read_parquet(f, columns=["Rndrng_NPI", "Rndrng_Prvdr_Ent_Cd", "HCPCS_Cd", "Tot_Benes", "year"]) for f in sorted(glob.glob(str(root / "raw/partb_api/partb_class_20*.parquet")))])
pb = pb[(pb.Rndrng_Prvdr_Ent_Cd == "I") & ~pb.HCPCS_Cd.str.match(r"^9[01]")].merge(lk, left_on="HCPCS_Cd", right_on="hcpcs"); pb = pb[pb.product_type == "biosimilar"]; pb["npi"] = pb.Rndrng_NPI.astype(str); pb["year"] = pb.year.astype(int)
rowsB3 = []
for c, gtag, l, risk, e2 in first_rows:
    if gtag != "all physicians": continue
    q = pb[(pb.drug_class == c) & pb.npi.isin(risk) & (pb.year >= l)]
    fy = q.groupby("npi").year.min(); q = q.merge(fy.rename("fy"), on="npi"); q = q[q.year == q.fy]
    big = q.groupby("npi").Tot_Benes.max()
    rowsB3.append({"class": c, "doctors_with_first_biosimilar_row": len(big), "min_benes": float(big.min()), "p25": float(big.quantile(.25)), "median": float(big.median()), "share_under_20": float((big < 20).mean()), "share_exactly_11": float((big == 11).mean())})
rB3 = pd.DataFrame(rowsB3); rB.to_csv(OUT["B"], index=False)
print("\nB(i)/(ii)/(iv): at-risk, events, censored share"); print(rB[~rB["sample"].str.contains("specialty")][["class", "sample", "launch_cohort", "definition", "at_risk_doctors", "events", "right_censored_share", "events_by_year"]].round(3).to_string(index=False))
print("\nB(iii) beneficiaries on the doctor's first observed biosimilar row (largest row in the first year):"); print(rB3.round(3).to_string(index=False))
print("\nB(v) by specialty group (core classes, filter g not applied):")
print(rB[rB["sample"] == "all physicians / specialty group"][["class", "definition", "at_risk_doctors", "events", "right_censored_share"]].round(3).to_string(index=False))
rB3.to_csv(T / f"feasibility_B_first_row_benes_{date}.csv", index=False)
# ================= D
op = {}
lag = s[s.year <= 2023].copy()
lead = pay[["npi", "year", "drug_class", "payments_from_originator_maker"]].copy(); lead["year"] -= 1; lead = lead.rename(columns={"payments_from_originator_maker": "pay_lead"})  # payment year t+1 aligned to outcome year t
lag = lag.merge(lead, on=["npi", "drug_class", "year"], how="left"); lag["pay_lead"] = lag.pay_lead.fillna(0.0); lag["Elead"] = np.log1p(lag.pay_lead)
exAm = lag[~(lag.maker.eq("Amgen") & (lag.year == 2023))]
rowsD = [{"item": "rows with t >= L_c and t <= 2023 (lag and lead payments available)", "value": len(lag)}, {"item": "doctors with lag and lead available", "value": lag.npi.nunique()},
         {"item": "correlation of E(t-1) with E(t+1), ln(1+$), rows", "value": float(lag.E.corr(lag.Elead))}, {"item": "correlation, Spearman", "value": float(lag.E.corr(lag.Elead, method='spearman'))},
         {"item": "rows excluding Amgen-class outcomes in 2023", "value": len(exAm)}, {"item": "doctors excluding Amgen-class outcomes in 2023", "value": exAm.npi.nunique()},
         {"item": "Amgen-class rows dropped (filgrastim and pegfilgrastim, t = 2023)", "value": len(lag) - len(exAm)}]
for c in L:
    xl = lag[lag.drug_class == c]; rowsD.append({"item": f"{c}: correlation E(t-1), E(t+1)", "value": float(xl.E.corr(xl.Elead)), "rows": len(xl)})
lk_all = pd.read_parquet(A / "lookup_manufacturers_20261120_pb"); ids = set(lk_all.maker_id.astype(str))
others = []; doc_all = set(); doc19 = set(); makers = set()
physnpi = set(d.npi)
for y in range(2015, 2025):
    x = pd.concat([pd.read_parquet(f, columns=["npi", "maker_id", "amount"]) for f in glob.glob(str(I / f"op_class_{y}.parquet/*.parquet"))]); x["maker_id"] = x.maker_id.astype(str); x["npi"] = x.npi.astype(str)
    x = x[~x.maker_id.isin(ids) & x.npi.isin(physnpi)]
    makers |= set(x.maker_id); doc_all |= set(x.npi)
    if y == 2019: doc19 = set(x.npi); m19 = set(x.maker_id)
rowsD += [{"item": "makers with no product in any class paying class physicians, 2015-2024", "value": len(makers)}, {"item": "makers with no product in any class paying class physicians in 2019", "value": len(m19)},
          {"item": "class physicians paid by at least one such maker, any year 2015-2024", "value": len(doc_all)}, {"item": "class physicians paid by at least one such maker in 2019", "value": len(doc19)},
          {"item": "class physicians in the sample (any class-year, t >= L_c)", "value": s.npi.nunique()}]
rD = pd.DataFrame(rowsD); rD.to_csv(OUT["D"], index=False); print("\nD:"); print(rD.round(3).to_string(index=False))
# ================= E
a = pd.read_parquet(A / "asp_quarterly_20261120_pb_2019_2024"); a = a[a.product_type == "biosimilar"]
rowsE = []
for c in L:
    for q in ("2022Q4", "2023Q4", "2024Q4"):
        g = a[(a.drug_class == c) & (a.quarter == q)]
        rowsE.append({"class": c, "quarter": q, "biosimilar_codes_in_file": len(g), "with_8pct_flag": int(g.flag_8pct.sum()), "without_8pct_flag": int((~g.flag_8pct).sum()), "codes_without": ", ".join(g[~g.flag_8pct].hcpcs)})
pyr = pd.read_parquet(A / "product_year", columns=["hcpcs", "drug_class", "product_type", "year", "units"]); pyr = pyr[pyr.product_type == "biosimilar"]
pre = pyr[pyr.year.between(2019, 2021) & (pyr.units > 0)].groupby("hcpcs").year.nunique()
tr = pd.read_csv(T / "13_asp_trajectory_by_code_quarter_20261120_2019on.csv"); r22 = tr[(tr.quarter == "2022Q3") & (tr.product_type == "biosimilar")].set_index("hcpcs").ratio_to_originator
q4 = a[a.quarter == "2022Q4"].set_index("hcpcs")
codes = sorted(a.hcpcs.unique())
cl_of = a.drop_duplicates("hcpcs").set_index("hcpcs").drug_class
rowsE2 = [{"hcpcs": h, "class": cl_of[h], "in_2022Q4_file": h in q4.index, "flag_8pct_2022Q4": bool(q4.flag_8pct[h]) if h in q4.index else None, "years_2019_2021_with_units": int(pre.get(h, 0)), "ratio_to_originator_2022Q3": float(r22.get(h, np.nan))} for h in codes]
rE2 = pd.DataFrame(rowsE2); rE = pd.DataFrame(rowsE); rE.to_csv(OUT["E"], index=False); rE2.to_csv(T / f"feasibility_E_by_code_{date}.csv", index=False)
print("\nE by class and quarter:"); print(rE.to_string(index=False)); print("\nE by code:"); print(rE2.round(3).to_string(index=False))
nq = rE2[(rE2.in_2022Q4_file) & (rE2.flag_8pct_2022Q4 == False)]
print("\nnon-qualifying at 2022Q4:", len(nq), "| excluding pegfilgrastim:", int((nq["class"] != "pegfilgrastim").sum()), "| classes (excl. peg):", sorted(set(nq[nq['class'] != 'pegfilgrastim']['class'])), "| with units 2019-2021:", int((nq.years_2019_2021_with_units > 0).sum()))
