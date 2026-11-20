"""QA report for the analysis tables -> outputs/qa_report.md (+ outputs/tables/qa_*.csv). Descriptive checks only.
Self-contained (pandas + pyarrow only) so it can run with `python -I` from another directory.
Usage: python -I scripts/06_qa.py <project_root> [tag] [table=folder ...]
   tag only (e.g. 20261118_pb): checks the rebuilt *_<tag> tables and writes qa_report_<tag>.md
   table=folder pairs (e.g. asp_quarterly=asp_quarterly_20261120_pb): check exactly those folders instead (other tables stay original); tag is then only the output suffix
"""
import sys
from pathlib import Path

import pandas as pd

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
TAG = sys.argv[2] if len(sys.argv) > 2 else ""
SUF = f"_{TAG}" if TAG else ""
REBUILT = {"lookup_manufacturers", "payments_doctor_year", "payments_doctor_class_year", "doctor_class_year"}
OVR = dict(a.split("=", 1) for a in sys.argv[3:])
A = root / "data/analysis"
OUT = root / "outputs"
if (OUT / f"qa_report{SUF}.md").exists():
    sys.exit(f"{OUT/('qa_report'+SUF+'.md')} exists; refusing to overwrite (move it or pass a new root)")

T = {t: pd.read_parquet(A / (OVR[t] if t in OVR else (t + SUF if (TAG and not OVR and t in REBUILT) else t))) for t in ["lookup_class_codes", "lookup_manufacturers", "asp_quarterly", "product_year",
                                         "payments_doctor_year", "payments_doctor_class_year", "doctor_class_year", "class_year"]}
dcy = T["doctor_class_year"].copy()
dcy["year"] = dcy["year"].astype(int)
T["doctor_class_year"] = dcy
HAS_SENS = "payments_from_biosimilar_makers_incl_partners" in T["payments_doctor_year"].columns
rows = []


def chk(name, result, ok, meaning):
    rows.append((name, result, {True: "PASS", False: "FAIL", None: "INFO"}[ok], meaning))


# 1. keys, row counts, distinct keys
KEYS = {"lookup_class_codes": ["hcpcs"], "lookup_manufacturers": ["maker_id", "drug_class"],
        "asp_quarterly": ["hcpcs", "quarter"], "product_year": ["hcpcs", "year"],
        "payments_doctor_year": ["npi", "year"], "payments_doctor_class_year": ["npi", "drug_class", "year"],
        "doctor_class_year": ["npi", "drug_class", "year"], "class_year": ["drug_class", "year"]}
kt = []
for t, k in KEYS.items():
    d = T[t]
    n, nd = len(d), len(d.drop_duplicates(subset=k))
    kt.append({"table": t, "key": "+".join(k), "rows": n, "distinct_keys": nd})
    chk(f"unique key: {t} ({'+'.join(k)})", f"{n:,} rows, {nd:,} distinct keys", n == nd,
        "each row is one unit of the key; duplicates would double count" if n == nd else "DUPLICATE KEYS: joins and sums would double count")
smp = pd.read_csv(A / "sample_1pct.csv", dtype={"npi": str})
sk = len(smp) == len(smp.drop_duplicates(subset=["npi", "drug_class", "year"]))
chk("unique key: sample_1pct (npi+drug_class+year)", f"{len(smp):,} rows, {smp.npi.nunique()} doctors", sk, "sample keeps whole doctors, so panels stay intact")
pd.DataFrame(kt).to_csv(OUT / f"tables/qa_keys{SUF}.csv", index=False)

# 2. null share per column
ns = []
for t, d in T.items():
    for c in d.columns:
        ns.append({"table": t, "column": c, "null_share": round(float(d[c].isna().mean()), 4)})
ns = pd.DataFrame(ns)
ns.to_csv(OUT / f"tables/qa_null_share{SUF}.csv", index=False)
nz = ns[ns.null_share > 0]

# 3. missing years
pb_years = sorted(dcy.year.unique())
chk("Part B years in doctor_class_year", f"{pb_years[0]}-{pb_years[-1]} ({len(pb_years)} years)", set(pb_years) == set(range(2013, 2025)),
    "all 12 Part B years 2013-2024 are present")
op_years = sorted(T["payments_doctor_year"].year.unique())
miss_op = [y for y in range(2013, 2025) if y not in op_years]
chk("Open Payments years loaded", ", ".join(map(str, op_years)), None,
    (f"not loaded: {miss_op}. 2013 was not requested and 2014 was skipped because the 2014 file has no NPI column; see docs/eda_log.md" if 2015 in op_years
     else f"missing {miss_op}: 2016-2018 links were not found; 2013-2015 were never requested (Open Payments starts 2013 but payments before 2019 are not loaded)"))
aspq = sorted(T["asp_quarterly"].quarter.unique())
_all = [f"{y}Q{q}" for y in range(int(aspq[0][:4]), int(aspq[-1][:4]) + 1) for q in range(1, 5) if aspq[0] <= f"{y}Q{q}" <= aspq[-1]]
_gap = [q for q in _all if q not in aspq]
chk("ASP quarters", f"{aspq[0]} to {aspq[-1]} ({len(aspq)} quarters)", None,
    "ASP files exist only from " + ("Oct 2022; no ASP price before 2022Q4" if aspq[0] == "2022Q4" else f"{aspq[0]}") + (f"; quarters not downloaded between them: {_gap}" if _gap else ""))

# 4. negatives and shares
neg = {}
for t, cols in {"doctor_class_year": ["units_originator", "units_biosimilar", "units_total", "spend_estimate", "n_benes_total"],
                "product_year": ["doctors", "units_original", "units", "spend_estimate"],
                "class_year": ["doctors", "units_total", "spend_estimate"],
                "payments_doctor_year": ["total_payments", "payments_from_originator_maker", "payments_from_biosimilar_makers",
                                         *(["payments_from_biosimilar_makers_incl_partners"] if HAS_SENS else []),
                                         "payments_from_both_role_makers", "payments_other"],
                "payments_doctor_class_year": ["total_payments", *(["payments_from_biosimilar_makers_incl_partners"] if HAS_SENS else [])]}.items():
    for c in cols:
        neg[f"{t}.{c}"] = int((T[t][c] < 0).sum())
bad = {k: v for k, v in neg.items() if v}
chk("no negative units, spend or payments", f"{len(neg)} columns checked, {sum(neg.values())} negative values" + (f": {bad}" if bad else ""),
    not bad, "a negative would signal a unit or sign error" if bad else "all counts and dollar columns are zero or positive")
SH = {"doctor_class_year": ["biosimilar_share", "highest_priced_product_share"],
      "class_year": ["biosimilar_share", "originator_share", "mean_doctor_biosimilar_share", "biosimilar_spend_share"],
      "product_year": ["share_of_quarters_flag_8pct", "share_of_quarters_amp_based"]}
oor = {}
for t, cols in SH.items():
    for c in cols:
        s = T[t][c].dropna()
        oor[f"{t}.{c}"] = int(((s < 0) | (s > 1 + 1e-9)).sum())
chk("shares within 0-1", f"{sum(len(v) for v in SH.values())} columns, {sum(oor.values())} outside", sum(oor.values()) == 0,
    "share columns are valid proportions" if sum(oor.values()) == 0 else f"OUT OF RANGE: { {k:v for k,v in oor.items() if v} }")

# 4b. rebuilt-table checks: sensitivity column vs main, partner rows kept out of main roles
if HAS_SENS:
    for t, a, b in [("payments_doctor_class_year", "payments_from_biosimilar_makers_incl_partners", "payments_from_biosimilar_makers"),
                    ("payments_doctor_year", "payments_from_biosimilar_makers_incl_partners", "payments_from_biosimilar_makers"),
                    ("doctor_class_year", "payments_prior_year_from_biosimilar_makers_incl_partners", "payments_prior_year_from_biosimilar_makers")]:
        x = T[t][[a, b]].dropna()
        viol = int((x[a] < x[b] - 1e-6).sum())
        chk(f"sensitivity column >= main column: {t}", f"{len(x):,} rows with values, {viol} violations", viol == 0,
            "partners can only add dollars to the biosimilar side, never remove them")
    lkm = T["lookup_manufacturers"]
    chk("partner rows flagged and separate", f"{int(lkm.partner_added.sum())} partner rows of {len(lkm)}; roles among main rows: "
        f"{lkm[~lkm.partner_added].role.value_counts().to_dict()}", bool(set(lkm[~lkm.partner_added].role) <= {"originator", "biosimilar"}),
        "main exposure roles come only from Purple Book strict and same-family rows; partners feed only the sensitivity column")

# 5. match rates per year
py = T["product_year"]
asp_codes = set(T["asp_quarterly"].dropna(subset=["drug_class"]).hcpcs)
_a = T["asp_quarterly"].dropna(subset=["drug_class"]).assign(y=lambda x: x.quarter.str[:4].astype(int))
ASP_Y0 = int(T["asp_quarterly"].quarter.str[:4].astype(int).min())
asp_year = {y: set(g.hcpcs) for y, g in _a.groupby("y")}
m = []
for y in sorted(py.year.unique()):
    p = py[(py.year == y) & (py.units > 0)]
    if y < ASP_Y0:
        m.append({"year": y, "hcpcs_with_units": len(p), "in_asp": None, "code_match": None, "unit_weighted_match": None, "code_match_same_year": None})
        continue
    hit = p.hcpcs.isin(asp_codes); hy = p.hcpcs.isin(asp_year.get(y, set()))
    m.append({"year": y, "hcpcs_with_units": len(p), "in_asp": int(hit.sum()), "code_match": round(hit.mean(), 4),
              "unit_weighted_match": round(p.units[hit].sum() / p.units.sum(), 4), "code_match_same_year": round(hy.mean(), 4)})
m = pd.DataFrame(m)
m.to_csv(OUT / f"tables/qa_match_partb_asp{SUF}.csv", index=False)
mm = m[m.year >= ASP_Y0]
chk(f"Part B to ASP match on HCPCS ({ASP_Y0}-2024)", "; ".join(f"{r.year}: {r.code_match:.0%} codes, {r.unit_weighted_match:.1%} units (same-year codes {r.code_match_same_year:.0%})" for r in mm.itertuples()),
    bool((mm.code_match >= 0.99).all()), f"every billed class code has an ASP price in some quarter of the ASP files; Part B years before {ASP_Y0} have no ASP file (not applicable)")
if "asp_quarterly" in OVR:
    orig = pd.read_parquet(A / "asp_quarterly"); new = T["asp_quarterly"]
    key = ["hcpcs", "quarter"]
    n2 = new[new.quarter.isin(orig.quarter.unique())].sort_values(key).reset_index(drop=True)[list(orig.columns)]
    o2 = orig.sort_values(key).reset_index(drop=True)
    same = len(n2) == len(o2) and n2.equals(o2)
    chk("asp_quarterly: original quarters unchanged", f"{len(o2):,} original rows vs {len(n2):,} rows of the same quarters in the new table; identical = {same}", same,
        "adding quarters must not change any row of the quarters already in the original table (2022Q4-2024Q4)")
    nq = sorted(set(new.quarter) - set(orig.quarter))
    n21 = new[new.quarter.isin(nq)]
    chk("asp_quarterly: all added quarters (every quarter not in the original table)", f"{nq}: {n21.groupby('quarter').size().to_dict()} rows; same 11 columns = {list(new.columns) == list(orig.columns)}; 8%-flag rows {int(n21.flag_8pct.sum())}; AMP-based {int(n21.flag_amp_based.sum())}",
        list(new.columns) == list(orig.columns) and int(n21.flag_8pct.sum()) == 0,
        "same schema as the original; no '8% of reference' flag is expected in any added quarter that precedes the October 2022 rule change")
    chk("asp_quarterly: spread rule", f"spread null exactly where AMP-based or limit missing: {bool(((new.spread_per_unit.isna()) == (new.flag_amp_based | new.payment_limit.isna())).all())}; non-null spread = limit x 6/106: {bool(((new.spread_per_unit - new.payment_limit*6/106).abs().dropna() < 1e-9).all())}",
        bool(((new.spread_per_unit.isna()) == (new.flag_amp_based | new.payment_limit.isna())).all()) and bool(((new.spread_per_unit - new.payment_limit*6/106).abs().dropna() < 1e-9).all()),
        "spread per unit follows the same formula in every quarter")
pdy = T["payments_doctor_year"]
npi_m = []
for y in sorted(dcy.year.unique()):
    cls_npis = set(dcy.loc[dcy.year == y, "npi"].astype(str))
    pay = set(pdy.loc[pdy.year == y, "npi"].astype(str)) if y in op_years else None
    npi_m.append({"year": y, "class_npis": len(cls_npis), "with_any_payment_row": None if pay is None else len(cls_npis & pay),
                  "match_rate": None if pay is None else round(len(cls_npis & pay) / len(cls_npis), 4)})
npi_m = pd.DataFrame(npi_m)
npi_m.to_csv(OUT / f"tables/qa_match_partb_openpayments{SUF}.csv", index=False)
mo = npi_m.dropna(subset=["match_rate"])
chk("Part B NPI to Open Payments (share of class doctors with any payment row that year)",
    "; ".join(f"{r.year}: {r.match_rate:.1%}" for r in mo.itertuples()), None,
    f"years without an Open Payments file ({sorted(set(dcy.year) - set(op_years))}) are not applicable. Earlier feasibility check found 88.2% for 2024; compare")

# 6. reconcile with raw Part B class pulls
lk = T["lookup_class_codes"][["hcpcs", "drug_class", "unit_multiplier"]]
rec = []
for y in range(2013, 2025):
    r = pd.read_parquet(root / f"raw/partb_api/partb_class_{y}.parquet", columns=["Rndrng_Prvdr_Ent_Cd", "HCPCS_Cd", "Tot_Srvcs"])
    r["Tot_Srvcs"] = pd.to_numeric(r["Tot_Srvcs"], errors="coerce")
    r = r[(r.Rndrng_Prvdr_Ent_Cd == "I") & ~r.HCPCS_Cd.str.match(r"^9[01]")].merge(lk, left_on="HCPCS_Cd", right_on="hcpcs")
    r["u"] = r.Tot_Srvcs * r.unit_multiplier
    for c, u in r.groupby("drug_class").u.sum().items():
        rec.append({"year": y, "drug_class": c, "raw_units": u})
rec = pd.DataFrame(rec).merge(dcy.groupby(["year", "drug_class"]).units_total.sum().reset_index(), on=["year", "drug_class"], how="outer")
rec = rec.merge(T["class_year"][["year", "drug_class", "units_total"]].rename(columns={"units_total": "class_year_units"}), on=["year", "drug_class"], how="outer")
rec["pct_diff"] = (rec.units_total - rec.raw_units) / rec.raw_units * 100
rec.to_csv(OUT / f"tables/qa_reconcile_units{SUF}.csv", index=False)
mx = rec.pct_diff.abs().max()
chk("doctor_class_year unit totals vs raw Part B class totals (individual, non-vaccine, x multiplier)",
    f"{len(rec)} class-years, max |diff| = {mx:.6f}%", bool(mx < 0.1 and rec.pct_diff.notna().all()),
    "tolerance 0.1%; raw totals come straight from raw/partb_api, so nothing was lost or double counted in the build")

# 7. doctors with >= 2 pre-2022 and >= 2 post-2022 years
both = dcy[(dcy.n_pre2022_years >= 2) & (dcy.n_post2022_years >= 2)].drop_duplicates(["npi", "drug_class"])
byc = both.groupby("drug_class").npi.nunique()
tot_pairs = dcy.drop_duplicates(["npi", "drug_class"]).groupby("drug_class").npi.nunique()
chk("doctors with >=2 pre-2022 and >=2 post-2022 years (2022 excluded; years with class units > 0)",
    f"{both.npi.nunique():,} doctors overall; " + "; ".join(f"{c} {byc.get(c,0):,}/{tot_pairs[c]:,}" for c in tot_pairs.index), None,
    "doctors who could contribute to an event-study style panel; trastuzumab is thin because of small-cell suppression")
pd.DataFrame({"doctors_with_2plus_pre_and_post": byc, "doctors_in_class": tot_pairs}).fillna(0).astype(int).to_csv(OUT / f"tables/qa_panel_balance{SUF}.csv")

# 8. prior-year coverage by year
cov = dcy.groupby("year").agg(rows=("npi", "size"), prior_available=("payments_prior_year_available", "mean"),
                              prior_total_null=("payments_prior_year_total", lambda s: s.isna().mean())).reset_index()
cov["prior_op_year_loaded"] = (cov.year - 1).isin(op_years)
cov.round(4).to_csv(OUT / f"tables/qa_openpayments_coverage{SUF}.csv", index=False)
avail = cov[cov.prior_available > 0].year.tolist()
consistent = bool((cov.prior_available.isin([0.0, 1.0])).all() and ((cov.prior_available == 1.0) == cov.prior_op_year_loaded).all()
                  and ((cov.prior_total_null == 1.0) == (cov.prior_available == 0.0)).all())
chk("prior-year payment columns: null exactly when the prior Open Payments year is missing",
    f"available outcome years: {avail[0]}-{avail[-1]}; null (not zero) for {sorted(set(cov.year) - set(avail))}", consistent,
    f"payment columns are null for outcome years {sorted(set(cov.year) - set(avail))} because the previous year's Open Payments file is not loaded; nulls are not zeros. "
    "payments_prior_year_available flags it")
# manufacturer evidence in prior-year columns
chk("zero-fill inside covered years", f"{int((dcy.loc[dcy.payments_prior_year_available, 'payments_prior_year_total'] == 0).sum()):,} doctor-class-years have 0 (no payment row in the prior year)",
    None, "within covered years a doctor with no payment row is coded 0, which is a real zero")

# write report
def md(df):
    return df.to_markdown(index=False) if hasattr(df, "to_markdown") else df.to_string(index=False)


try:
    import tabulate  # noqa: F401
    have_tab = True
except ImportError:
    have_tab = False


def table(df):
    if have_tab:
        return df.to_markdown(index=False)
    cols = list(df.columns)
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for r in df.itertuples(index=False):
        lines.append("| " + " | ".join("" if pd.isna(v) else str(v).replace("|", "/") for v in r) + " |")
    return "\n".join(lines)


res = pd.DataFrame(rows, columns=["check", "result", "pass/fail", "meaning"])
npass, nfail = (res["pass/fail"] == "PASS").sum(), (res["pass/fail"] == "FAIL").sum()
rep = [f"# QA report: analysis tables\n", f"Built from `data/analysis/` (descriptive checks only). {npass} PASS, {nfail} FAIL, "
       f"{(res['pass/fail']=='INFO').sum()} INFO (a value to read, not a threshold).\n", table(res), "\n## Row counts and distinct keys\n", table(pd.DataFrame(kt)),
       "\n## Part B to ASP match by year\n", table(m), "\n## Part B NPI to Open Payments by year\n", table(npi_m),
       "\n## Prior-year payment coverage by outcome year\n", table(cov.round(4)),
       "\n## Unit reconciliation (largest absolute differences)\n", table(rec.reindex(rec.pct_diff.abs().sort_values(ascending=False).index).head(8).round(6)),
       "\n## Columns with any nulls (full list: outputs/tables/qa_null_share.csv)\n", table(nz)]
(OUT / f"qa_report{SUF}.md").write_text("\n".join(rep) + "\n")
print(table(res))
