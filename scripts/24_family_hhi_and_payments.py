"""(1) Manufacturer-family HHI by class and year 2013-2024 (units and spend), Purple Book family rule, compared with the brand-level table;
(2) originator-maker payments per class doctor by PAYMENT year 2015-2024 (physicians only, and all class doctors), with launch year and event time.
Descriptive; aggregates only; pandas + matplotlib; run with `python -I`. Inputs: raw/partb_api class pulls, lookup_class_codes, pb_class_products_20261118.csv (Purple Book),
payments_doctor_class_year_20261120_pb, doctor_class_year_20261120_pb, launch_year_class_summary_20261120.csv. No downloads. NEW files only.
Entity = Purple Book applicant of the code's brand (current license holder, applied to every year), merged by the family rule (Pfizer/Hospira, Janssen, Genentech, Celltrion,
Accord, Lupin); the originator is one entity; legacy and current originator codes are one product. Usage: python -I scripts/24_family_hhi_and_payments.py <project_root> <date>"""
import glob, re, sys
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

root, date = Path(sys.argv[1]).resolve(), sys.argv[2]
T, FIG, A = root / "outputs/tables", root / "outputs/figures", root / "data/analysis"
o = {"fam": T / f"11_concentration_hhi_manufacturer_family_by_class_year_{date}.csv", "map": T / f"11_code_to_manufacturer_family_{date}.csv",
     "pay": T / f"11_originator_maker_payments_by_payment_year_{date}.csv", "fig": FIG / f"11_concentration_hhi_family_vs_brand_{date}.png"}
for p in o.values():
    if p.exists():
        sys.exit(f"{p} exists; refusing to overwrite")
CLASSES = ["bevacizumab", "rituximab", "trastuzumab", "infliximab", "filgrastim", "pegfilgrastim"]
lk = pd.read_parquet(A / "lookup_class_codes")
# ---- code -> entity
pbp = pd.read_csv(T / "pb_class_products_20261118.csv")
pbp["k"] = pbp["Proprietary Name"].str.lower().str.strip(); lk["k"] = lk.brand_name.str.lower().str.strip()
pbp = pbp.sort_values("Marketing Status", key=lambda s: s.ne("Rx"))  # prefer the active (Rx) row
pbp = pbp.drop_duplicates(["k", "drug_class"])
m = lk.merge(pbp[["k", "drug_class", "Applicant"]], on=["k", "drug_class"], how="left")
assert m.Applicant.notna().all(), m[m.Applicant.isna()]


def family(a):
    n = re.sub(r"[^a-z ]", " ", a.lower()).split()
    n = " ".join(n)
    for fam, pre in (("Pfizer", ("pfizer", "hospira")), ("Janssen", ("janssen",)), ("Genentech", ("genentech",)), ("Celltrion", ("celltrion",)), ("Accord", ("accord",)), ("Lupin", ("lupin",))):
        if n.startswith(pre):
            return fam
    return re.sub(r"\b(inc|llc|ltd|co|corp|corporation|company|pharmaceuticals|pharmaceutical|biologics|biosciences|usa|unlimited)\b", "", n).strip().title()


m["entity"] = m.Applicant.map(family)
m[["drug_class", "hcpcs", "product_type", "brand_name", "Applicant", "entity"]].to_csv(o["map"], index=False)
print(m[["drug_class", "hcpcs", "brand_name", "Applicant", "entity"]].to_string(index=False))
# ---- Part B units and spend
pb = pd.concat([pd.read_parquet(x, columns=["Rndrng_Prvdr_Ent_Cd", "HCPCS_Cd", "Tot_Srvcs", "Avg_Mdcr_Alowd_Amt", "year"]) for x in sorted(glob.glob(str(root / "raw/partb_api/partb_class_20*.parquet")))])
pb = pb[(pb.Rndrng_Prvdr_Ent_Cd == "I") & ~pb.HCPCS_Cd.str.match(r"^9[01]")].merge(m[["hcpcs", "drug_class", "product_type", "brand_name", "entity", "unit_multiplier"]], left_on="HCPCS_Cd", right_on="hcpcs")
pb["units"] = pb.Tot_Srvcs * pb.unit_multiplier; pb["spend"] = pb.Tot_Srvcs * pb.Avg_Mdcr_Alowd_Amt; pb["year"] = pb.year.astype(int)
rows = []
for (c, y), g in pb.groupby(["drug_class", "year"]):
    out = {"drug_class": c, "year": y}
    for lvl, key in (("family", "entity"), ("brand", "brand_name")):
        e = g.groupby(key).agg(units=("units", "sum"), spend=("spend", "sum"))
        su, ss = e.units / e.units.sum(), e.spend / e.spend.sum()
        out[f"{lvl}_entities_with_units"] = int((e.units > 0).sum()); out[f"{lvl}_hhi_units"] = float(10000 * (su ** 2).sum()); out[f"{lvl}_hhi_spend"] = float(10000 * (ss ** 2).sum())
        if lvl == "family":
            out["largest_entity"] = su.idxmax(); out["largest_entity_unit_share"] = float(su.max())
            orig = g[g.product_type == "originator"].units.sum(); out["originator_maker_unit_share"] = float(orig / g.units.sum())
    out["level_label"] = "manufacturer_family (Purple Book family rule); brand_* columns = brand-level"
    rows.append(out)
h = pd.DataFrame(rows); h.to_csv(o["fam"], index=False)
dif = max((h.family_hhi_units - h.brand_hhi_units).abs().max(), (h.family_hhi_spend - h.brand_hhi_spend).abs().max())
print("max abs difference family vs brand HHI (units and spend):", float(dif), "| class-years", len(h), "| entities vs brands equal:", bool((h.family_entities_with_units == h.brand_entities_with_units).all()))
multi = m.groupby(["drug_class", "entity"]).hcpcs.nunique(); print("entities with more than one brand in a class:", multi[multi > 1].to_dict() or "none (originator legacy/current codes count as one brand)")
# ---- figure
INK, INK2, SURF, GRID, BLUE, ORANGE = "#0b0b0b", "#52514e", "#fcfcfb", "#e3e2de", "#2a78d6", "#eb6834"
f, axs = plt.subplots(2, 3, figsize=(11, 6.3), sharex=True, sharey=True, facecolor=SURF)
for ax, c in zip(axs.flat, CLASSES):
    ax.set_facecolor(SURF); s = h[h.drug_class == c]
    ax.plot(s.year, s.family_hhi_units, color=BLUE, lw=3.2, label="manufacturer-family level")
    ax.plot(s.year, s.brand_hhi_units, color=ORANGE, lw=1.4, ls="--", label="brand level")
    ax.set_title(c, loc="left", fontsize=10, fontweight="bold", color=INK); ax.set_xticks(range(2013, 2025, 2)); ax.set_ylim(0, 10300)
    for sp in ("top", "right", "left"): ax.spines[sp].set_visible(False)
    ax.spines["bottom"].set_color(GRID); ax.grid(axis="y", color=GRID, lw=0.7); ax.set_axisbelow(True); ax.tick_params(colors=INK2, labelsize=8)
for ax in axs[:, 0]: ax.set_ylabel("HHI of units (10,000 = one seller)", fontsize=8, color=INK2)
hd, lb = axs.flat[0].get_legend_handles_labels(); f.legend(hd, lb, loc="lower center", ncol=2, frameon=False, fontsize=8.5, labelcolor=INK2)
f.suptitle("Concentration of units by class, manufacturer-family vs brand level, 2013-2024", x=0.01, ha="left", fontsize=11, fontweight="bold", color=INK)
f.text(0.01, 0.945, "Entity = current Purple Book license holder, applied to every year. The two lines coincide because no maker has two brands in one class. Descriptive only.", fontsize=7.5, color=INK2)
f.tight_layout(rect=(0, 0.05, 1, 0.93)); f.savefig(o["fig"], dpi=150, facecolor=SURF); plt.close(f)
# ---- payments by payment year
ls = pd.read_csv(T / "launch_year_class_summary_20261120.csv"); L = dict(zip(ls["class"], ls["first_biosimilar_in_partb(>=11 doctors)"].astype(int)))
d = pd.read_parquet(A / "doctor_class_year_20261120_pb", columns=["npi", "drug_class", "year", "specialty"]); d["year"] = d.year.astype(int); d["npi"] = d.npi.astype(str)
p = pd.read_parquet(A / "payments_doctor_class_year_20261120_pb", columns=["npi", "year", "drug_class", "payments_from_originator_maker"]); p["year"] = p.year.astype(int); p["npi"] = p.npi.astype(str)
d = d[d.year >= 2015].merge(p, on=["npi", "drug_class", "year"], how="left"); d["pay"] = d.payments_from_originator_maker.fillna(0.0)  # no recorded payment row = 0
nonp = {"Nurse Practitioner", "Physician Assistant", "Certified Clinical Nurse Specialist"}
d["phys"] = ~d.specialty.isin(nonp)
rows = []
for (c, y), g in d.groupby(["drug_class", "year"]):
    r = {"drug_class": c, "payment_year": y, "launch_year": L[c], "event_time_payment_year_minus_launch": y - L[c], "is_launch_year": y == L[c]}
    for lab, x in (("physicians", g[g.phys]), ("all_clinicians", g)):
        nz = x[x.pay > 0].pay
        r.update({f"{lab}_class_doctors": len(x), f"{lab}_mean_usd": float(x.pay.mean()), f"{lab}_median_usd": float(x.pay.median()), f"{lab}_share_above_0": float((x.pay > 0).mean()),
                  f"{lab}_median_usd_among_paid": float(nz.median()) if len(nz) else None})
    rows.append(r)
pay = pd.DataFrame(rows); pay.to_csv(o["pay"], index=False)
pd.set_option("display.width", 250)
for c in ("bevacizumab", "rituximab"):
    print(c, "launch", L[c]); print(pay[pay.drug_class == c][["payment_year", "event_time_payment_year_minus_launch", "physicians_class_doctors", "physicians_mean_usd", "physicians_median_usd", "physicians_median_usd_among_paid", "physicians_share_above_0", "all_clinicians_class_doctors", "all_clinicians_mean_usd", "all_clinicians_share_above_0"]].round(3).to_string(index=False))
print(pay.pivot(index="payment_year", columns="drug_class", values="physicians_mean_usd").round(0).to_string())
print(pay.pivot(index="payment_year", columns="drug_class", values="physicians_share_above_0").round(3).to_string())
print(pay.pivot(index="payment_year", columns="drug_class", values="physicians_class_doctors").to_string())
