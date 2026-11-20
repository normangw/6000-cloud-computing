"""Heavy-tail checks (aggregates only; pandas + pyarrow; `python -I`; read-only).
1. The largest 2022 payment from a Pfizer-family payer: recipient type, nature, whether the recipient is a class doctor in any year, payer entity (printed only; no identifiers).
2. Top 10 payment amounts per year 2015-2024 among originator-side family payments (makers with role originator in the 20261120 lookup, main rows) to class doctors, with nature
   and payer entity (no recipient identifiers); the 99th percentile of per-doctor prior-year originator-maker exposure by class and outcome year; and the effect of winsorizing at the
   99th percentile on the exposure headline numbers (share above $0, mean $ per class doctor).
Writes NEW aggregate CSVs. Usage: python -I scripts/26_heavy_tail_checks.py <project_root> <date>"""
import glob, sys
from pathlib import Path
import numpy as np
import pandas as pd
import pyarrow.dataset as ds

root, date = Path(sys.argv[1]).resolve(), sys.argv[2]
T, A, I = root / "outputs/tables", root / "data/analysis", root / "data/interim"
o = {"top": T / f"op_top10_originator_side_payments_by_year_{date}.csv", "p99": T / f"exposure_p99_and_winsor_effect_{date}.csv"}
for p in o.values():
    if p.exists():
        sys.exit(f"{p} exists; refusing to overwrite")
dcy = pd.read_parquet(A / "doctor_class_year_20261120_pb", columns=["npi", "drug_class", "year", "specialty", "payments_prior_year_available", "payments_prior_year_from_originator_maker"])
dcy["npi"] = dcy.npi.astype(str); dcy["year"] = dcy.year.astype(int)
class_npis = set(dcy.npi)
# ---- 1. largest 2022 Pfizer-family payment
d22 = ds.dataset(str(I / "op_2022/full.parquet"), format="parquet")
t = d22.to_table(columns=["recipient_type", "npi", "maker_id", "maker_name", "nature", "amount", "program_year"], filter=ds.field("amount") > 1e8).to_pandas()
print("2022 rows above $100M (all payers):", len(t), "| payers:", sorted(t.maker_name.unique()))
pf = t[t.maker_name.str.lower().str.contains("pfizer|hospira")].sort_values("amount", ascending=False)
print("Pfizer-family rows above $100M:", len(pf))
for r in pf.itertuples():
    npi = None if pd.isna(r.npi) else str(r.npi)
    print(f"  amount ${r.amount:,.2f} | recipient_type={r.recipient_type} | nature={r.nature} | payer={r.maker_name} (id {r.maker_id}) | NPI present={npi is not None} | class doctor in any year={(npi in class_npis) if npi else False}")
lk = pd.read_parquet(A / "lookup_manufacturers_20261120_pb"); lk["maker_id"] = lk.maker_id.astype(str)
print("payer in lookup by id:", {str(m): sorted(set(zip(lk[lk.maker_id == str(m)].drug_class, lk[lk.maker_id == str(m)].role))) for m in pf.maker_id.unique()})
# ---- 2a. top 10 originator-side payments to class doctors
orig_ids = set(lk[(~lk.partner_added) & (lk.role.isin(["originator", "both"]))].maker_id)
rows = []
for y in range(2015, 2025):
    f = glob.glob(str(I / f"op_class_{y}.parquet/*.parquet"))
    x = pd.concat([pd.read_parquet(p, columns=["maker_id", "maker_name", "amount", "nature"]) for p in f]); x["maker_id"] = x.maker_id.astype(str)
    x = x[x.maker_id.isin(orig_ids)].sort_values("amount", ascending=False)
    tot = x.amount.sum()
    for k, r in enumerate(x.head(10).itertuples(), 1):
        rows.append({"year": y, "rank": k, "amount_usd": r.amount, "nature": r.nature, "payer": r.maker_name, "share_of_year_originator_side_total": r.amount / tot, "year_total_usd": tot, "year_rows": len(x)})
top = pd.DataFrame(rows); top.to_csv(o["top"], index=False)
pd.set_option("display.width", 300); pd.set_option("display.max_colwidth", 90); pd.set_option("display.max_rows", 200)
print("\ntop 10 per year (amount | nature | payer | share of the year's originator-side total)")
for y, g in top.groupby("year"):
    print(y, "total $%s rows %s" % (f"{g.year_total_usd.iloc[0]:,.0f}", g.year_rows.iloc[0]), "| top-1 share %.4f | top-10 share %.4f" % (g.share_of_year_originator_side_total.iloc[0], g.share_of_year_originator_side_total.sum()))
    print(g[["rank", "amount_usd", "nature", "payer"]].round(2).to_string(index=False, header=False))
# ---- 2b. p99 and winsorizing effect (outcome-year exposure, all class doctors; and physicians only)
P = "payments_prior_year_from_originator_maker"
x = dcy[dcy.payments_prior_year_available]
res = []
for (c, y), g in x.groupby(["drug_class", "year"]):
    v = g[P]; q = v.quantile(.99); paid = v[v > 0]; w = v.clip(upper=q)
    res.append({"drug_class": c, "outcome_year": y, "payment_year": y - 1, "class_doctors": len(g), "p99_all": q, "p99_among_paid": paid.quantile(.99) if len(paid) else np.nan, "max": v.max(),
                "mean_raw": v.mean(), "mean_winsorized_p99_all": w.mean(), "pct_change_in_mean": 100 * (w.mean() / v.mean() - 1) if v.mean() > 0 else np.nan,
                "share_above_0_raw": (v > 0).mean(), "share_above_0_winsorized": (w > 0).mean(), "doctors_capped": int((v > q).sum()), "top_doctor_share_of_class_year_dollars": v.max() / v.sum() if v.sum() > 0 else np.nan})
r = pd.DataFrame(res); r.to_csv(o["p99"], index=False)
print("\np99 (all class doctors incl zeros) by class and outcome year:"); print(r.pivot(index="outcome_year", columns="drug_class", values="p99_all").round(1).to_string())
print("p99 among paid:"); print(r.pivot(index="outcome_year", columns="drug_class", values="p99_among_paid").round(0).to_string())
print("max single doctor-class-year exposure:"); print(r.pivot(index="outcome_year", columns="drug_class", values="max").round(0).to_string())
print("share_above_0 changed by winsorizing:", bool((r.share_above_0_raw != r.share_above_0_winsorized).any()), "| doctors capped per class-year (max):", int(r.doctors_capped.max()))
print("percent change in the mean exposure per class doctor when winsorized at p99:"); print(r.pivot(index="outcome_year", columns="drug_class", values="pct_change_in_mean").round(1).to_string())
print("largest single doctor's share of class-year dollars (max over class-years) by class:"); print(r.groupby("drug_class").top_doctor_share_of_class_year_dollars.max().round(3).to_string())
