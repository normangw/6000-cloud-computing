"""Adds median and winsorized (99th percentile, within class-year, physicians only) mean to the payment-year originator-maker payments, by class and payment year 2015-2024.
Same population as `11_originator_maker_payments_by_payment_year_20261120.csv` (class doctors billing the class in the same year; physicians only; no payment row = $0).
Writes a NEW aggregate CSV; the existing tables are not changed. Usage: python -I scripts/27_payment_year_winsorized.py <project_root> <date>"""
import sys
from pathlib import Path
import pandas as pd

root, date = Path(sys.argv[1]).resolve(), sys.argv[2]
T, A = root / "outputs/tables", root / "data/analysis"
out = T / f"11_originator_maker_payments_winsorized_by_payment_year_{date}.csv"
if out.exists():
    sys.exit(f"{out} exists; refusing to overwrite")
d = pd.read_parquet(A / "doctor_class_year_20261120_pb", columns=["npi", "drug_class", "year", "specialty"]); d["year"] = d.year.astype(int); d["npi"] = d.npi.astype(str)
p = pd.read_parquet(A / "payments_doctor_class_year_20261120_pb", columns=["npi", "year", "drug_class", "payments_from_originator_maker"]); p["year"] = p.year.astype(int); p["npi"] = p.npi.astype(str)
d = d[d.year >= 2015].merge(p, on=["npi", "drug_class", "year"], how="left"); d["pay"] = d.payments_from_originator_maker.fillna(0.0)
d = d[~d.specialty.isin({"Nurse Practitioner", "Physician Assistant", "Certified Clinical Nurse Specialist"})]
rows = []
for (c, y), g in d.groupby(["drug_class", "year"]):
    v = g.pay; cap = v.quantile(.99); paid = v[v > 0]
    rows.append({"drug_class": c, "payment_year": y, "physician_class_doctors": len(g), "share_above_0": (v > 0).mean(), "mean_usd_raw": v.mean(), "median_usd": v.median(),
                 "median_usd_among_paid": paid.median() if len(paid) else None, "p99_cap_usd": cap, "mean_usd_winsorized_p99": v.clip(upper=cap).mean(),
                 "pct_change_in_mean": 100 * (v.clip(upper=cap).mean() / v.mean() - 1) if v.mean() > 0 else None, "doctors_capped": int((v > cap).sum())})
r = pd.DataFrame(rows); r.to_csv(out, index=False)
pd.set_option("display.width", 250)
x = r[r.drug_class.isin(["bevacizumab", "rituximab"])]
print(x[["drug_class", "payment_year", "share_above_0", "mean_usd_raw", "median_usd", "median_usd_among_paid", "mean_usd_winsorized_p99", "pct_change_in_mean"]].round(3).to_string(index=False))
chk = pd.read_csv(T / "11_originator_maker_payments_by_payment_year_20261120.csv")
m = r.merge(chk, on=["drug_class", "payment_year"]); print("check vs existing table: max abs diff raw mean", float((m.mean_usd_raw - m.physicians_mean_usd).abs().max()), "| share", float((m.share_above_0 - m.physicians_share_above_0).abs().max()))
print("pct change in mean, all classes: median", round(r.pct_change_in_mean.median(), 1), "| bev+rit median", round(x.pct_change_in_mean.median(), 1), "| min/max", round(r.pct_change_in_mean.min(), 1), round(r.pct_change_in_mean.max(), 1))
