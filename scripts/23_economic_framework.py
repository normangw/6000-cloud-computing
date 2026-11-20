"""Economic-framework tables and figures (descriptive; aggregates only; pandas + matplotlib; run with `python -I`). Inputs are our own small Part B class pulls
(raw/partb_api, 12 files), lookup_class_codes, asp_quarterly_20261120_pb and doctor_class_year_20261120_pb. No new downloads. Writes NEW files with the _<date> suffix.
 A. allowed amount per unit (Part B): units-weighted average Medicare allowed amount per converted billing unit = sum(Tot_Srvcs x Avg_Mdcr_Alowd_Amt) / sum(Tot_Srvcs x unit_multiplier),
    individual providers only, vaccines (90xxx, 91xxx) excluded; by class x year x product type (pooled) and by HCPCS code. Allowed amount is what Medicare pays (ASP plus add-on, lagged), not what the practice pays.
 B. concentration: Herfindahl-Hirschman index (HHI, sum of squared shares x 10,000) of units across PRODUCTS (brands; legacy and current originator codes merged) per class-year; also on spend.
 C. originator maker payments to class doctors by outcome year (payment year = outcome year - 1) and event time relative to the launch year.
 D. ASP trajectory: originator limit and each biosimilar limit per converted billing unit per quarter, ratio biosimilar / originator.
Usage: python -I scripts/23_economic_framework.py <project_root> <date>"""
import glob
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

root, date = Path(sys.argv[1]).resolve(), sys.argv[2]
T, FIG, A = root / "outputs/tables", root / "outputs/figures", root / "data/analysis"
names = {"allowed_code": f"12_allowed_per_unit_by_code_{date}.csv", "allowed_pool": f"12_allowed_per_unit_by_class_year_{date}.csv", "hhi": f"11_concentration_hhi_by_class_year_{date}.csv",
         "pay": f"11_originator_maker_payments_by_class_year_{date}.csv", "asp": f"13_asp_trajectory_by_code_quarter_{date}.csv"}
figs = {"allowed": f"12_allowed_per_unit_by_class_{date}.png", "asp_core": f"13_asp_trajectory_core_{date}.png", "asp_desc": f"13_asp_trajectory_descriptive_{date}.png"}
for n in list(names.values()):
    if (T / n).exists():
        sys.exit(f"{T / n} exists; refusing to overwrite")
for n in figs.values():
    if (FIG / n).exists():
        sys.exit(f"{FIG / n} exists; refusing to overwrite")
CLASSES = ["bevacizumab", "rituximab", "trastuzumab", "infliximab", "filgrastim", "pegfilgrastim"]
lk = pd.read_parquet(A / "lookup_class_codes")[["hcpcs", "drug_class", "product_type", "brand_name", "unit_multiplier", "low_confidence_prices"]]
INK, INK2, SURF, GRID, BLUE, ORANGE, GRAY = "#0b0b0b", "#52514e", "#fcfcfb", "#e3e2de", "#2a78d6", "#eb6834", "#8a8985"

# ---------------- A. allowed amount per unit
f = sorted(glob.glob(str(root / "raw/partb_api/partb_class_20*.parquet")))
pb = pd.concat([pd.read_parquet(x, columns=["Rndrng_NPI", "Rndrng_Prvdr_Ent_Cd", "HCPCS_Cd", "Tot_Benes", "Tot_Srvcs", "Avg_Mdcr_Alowd_Amt", "year"]) for x in f])
pb = pb[(pb.Rndrng_Prvdr_Ent_Cd == "I") & ~pb.HCPCS_Cd.str.match(r"^9[01]")]
pb = pb.merge(lk, left_on="HCPCS_Cd", right_on="hcpcs", how="inner")
pb["units"] = pb.Tot_Srvcs * pb.unit_multiplier; pb["spend"] = pb.Tot_Srvcs * pb.Avg_Mdcr_Alowd_Amt; pb["year"] = pb.year.astype(int)
print("Part B rows used", len(pb), "years", sorted(pb.year.unique())[0], sorted(pb.year.unique())[-1])
code = (pb.groupby(["drug_class", "product_type", "hcpcs", "brand_name", "year"]).agg(doctors=("Rndrng_NPI", "nunique"), rows=("hcpcs", "size"), units=("units", "sum"), spend=("spend", "sum")).reset_index())
code["allowed_per_unit"] = code.spend / code.units
code.to_csv(T / names["allowed_code"], index=False)
pool = pb.groupby(["drug_class", "product_type", "year"]).agg(doctors=("Rndrng_NPI", "nunique"), units=("units", "sum"), spend=("spend", "sum")).reset_index()
pool["allowed_per_unit"] = pool.spend / pool.units
w = pool.pivot(index=["drug_class", "year"], columns="product_type", values=["allowed_per_unit", "units", "doctors"])
w.columns = [f"{a}_{b}" for a, b in w.columns]; w = w.reset_index()
w["biosimilar_over_originator"] = w.allowed_per_unit_biosimilar / w.allowed_per_unit_originator
w.to_csv(T / names["allowed_pool"], index=False)
cy = pd.read_csv(T / "03_class_year_summary.csv")
chk = pool.groupby(["drug_class", "year"]).units.sum().reset_index().merge(cy[["drug_class", "year", "units_total"]], on=["drug_class", "year"])
print("check A: pooled units vs 03_class_year_summary units_total, max relative diff", float(((chk.units - chk.units_total).abs() / chk.units_total).max()), "rows compared", len(chk))

# ---------------- B. concentration (product = brand)
pr = pb.groupby(["drug_class", "brand_name", "product_type", "year"]).agg(units=("units", "sum"), spend=("spend", "sum")).reset_index()
rows = []
for (c, y), g in pr.groupby(["drug_class", "year"]):
    su, ss = g.units / g.units.sum(), g.spend / g.spend.sum()
    top = g.loc[g.units.idxmax()]
    rows.append({"drug_class": c, "year": y, "products_with_units": int((g.units > 0).sum()), "hhi_units": float(10000 * (su ** 2).sum()), "hhi_spend": float(10000 * (ss ** 2).sum()),
                 "largest_product": top.brand_name, "largest_product_type": top.product_type, "largest_unit_share": float(su.max()),
                 "originator_unit_share": float(g[g.product_type == "originator"].units.sum() / g.units.sum())})
hh = pd.DataFrame(rows); hh.to_csv(T / names["hhi"], index=False)

# ---------------- C. originator-maker payments by outcome year
P = "payments_prior_year_from_originator_maker"
d = pd.read_parquet(A / "doctor_class_year_20261120_pb", columns=["npi", "drug_class", "year", P, "payments_prior_year_available"])
d["year"] = d.year.astype(int); d = d[d.payments_prior_year_available]
ls = pd.read_csv(T / "launch_year_class_summary_20261120.csv"); L = dict(zip(ls["class"], ls["first_biosimilar_in_partb(>=11 doctors)"].astype(int)))
rows = []
for (c, y), g in d.groupby(["drug_class", "year"]):
    nz = g[g[P] > 0][P]
    rows.append({"drug_class": c, "outcome_year": y, "payment_year": y - 1, "launch_year": L[c], "event_time_outcome_minus_launch": y - L[c], "class_doctors": len(g),
                 "total_usd": float(g[P].sum()), "mean_usd_per_class_doctor": float(g[P].mean()), "share_with_payment_above_0": float((g[P] > 0).mean()),
                 "median_usd_among_paid": float(nz.median()) if len(nz) else None, "p90_usd_among_paid": float(nz.quantile(.9)) if len(nz) else None})
pay = pd.DataFrame(rows); pay.to_csv(T / names["pay"], index=False)

# ---------------- D. ASP trajectory
a = pd.read_parquet(A / "asp_quarterly_20261120_pb")
a = a[a.drug_class.notna()].merge(lk[["hcpcs", "brand_name", "unit_multiplier", "low_confidence_prices"]], on="hcpcs", how="left")
a["limit_per_unit"] = a.payment_limit / a.unit_multiplier
o = a[a.product_type == "originator"].groupby(["drug_class", "quarter"]).limit_per_unit.mean().rename("originator_limit_per_unit").reset_index()
n_o = a[a.product_type == "originator"].groupby(["drug_class", "quarter"]).hcpcs.nunique().max()
a = a.merge(o, on=["drug_class", "quarter"], how="left")
a["ratio_to_originator"] = a.limit_per_unit / a.originator_limit_per_unit
a[["drug_class", "product_type", "hcpcs", "brand_name", "quarter", "payment_limit", "dosage", "unit_multiplier", "limit_per_unit", "originator_limit_per_unit", "ratio_to_originator",
   "flag_amp_based", "flag_8pct", "low_confidence_prices"]].sort_values(["drug_class", "hcpcs", "quarter"]).to_csv(T / names["asp"], index=False)
print("max originator codes in one class-quarter:", int(n_o))

# ---------------- figures
QS = [f"{y}Q{q}" for y in (2021, 2022, 2023, 2024) for q in range(1, 5)]
X = {q: i for i, q in enumerate(QS)}


def style(ax):
    ax.set_facecolor(SURF)
    for s in ("top", "right", "left"): ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(GRID); ax.grid(axis="y", color=GRID, lw=0.7); ax.set_axisbelow(True); ax.tick_params(colors=INK2, labelsize=7.5)


f1, axs = plt.subplots(2, 3, figsize=(11, 6.4), sharex=True, facecolor=SURF)
for ax, c in zip(axs.flat, CLASSES):
    style(ax)
    for pt, col, lab in (("originator", BLUE, "originator"), ("biosimilar", ORANGE, "biosimilars pooled")):
        s = pool[(pool.drug_class == c) & (pool.product_type == pt)].sort_values("year")
        ax.plot(s.year, s.allowed_per_unit, color=col, lw=2, marker="o", ms=3.5, label=lab)
    ax.set_title(c + (" (low-confidence prices)" if c == "pegfilgrastim" else ""), loc="left", fontsize=10, fontweight="bold", color=INK)
    ax.set_xticks(range(2013, 2025, 2)); ax.set_ylim(bottom=0)
for ax in axs[:, 0]: ax.set_ylabel("allowed amount per billing unit ($)", fontsize=8, color=INK2)
h, l = axs.flat[0].get_legend_handles_labels(); f1.legend(h, l, loc="lower center", ncol=2, frameon=False, fontsize=8.5, labelcolor=INK2)
f1.suptitle("Medicare allowed amount per unit, originator vs biosimilar, 2013-2024 (units-weighted, individual providers)", x=0.01, ha="left", fontsize=11, fontweight="bold", color=INK)
f1.text(0.01, 0.945, "What Medicare pays (ASP plus add-on, lagged), not what the practice pays. Biosimilars absent before launch. Filgrastim has no 2013 rows. Descriptive only.", fontsize=7.5, color=INK2)
f1.tight_layout(rect=(0, 0.05, 1, 0.93)); f1.savefig(FIG / figs["allowed"], dpi=150, facecolor=SURF); plt.close(f1)


def asp_fig(classes, path, title):
    f2, axs = plt.subplots(2, len(classes), figsize=(5.2 * len(classes) if len(classes) < 3 else 3.6 * len(classes), 6.6), sharex=True, facecolor=SURF, squeeze=False)
    for j, c in enumerate(classes):
        g = a[a.drug_class == c]
        for r, (col_name, ylab) in enumerate((("limit_per_unit", "payment limit per billing unit ($)"), ("ratio_to_originator", "biosimilar limit / originator limit"))):
            ax = axs[r, j]; style(ax)
            ax.axvspan(X["2021Q4"] + 0.5, X["2022Q4"] - 0.5, color=GRID, alpha=0.7, lw=0)
            if r == 0:
                s = g[g.product_type == "originator"].groupby("quarter")[col_name].mean().reindex(QS)
                ax.plot(range(len(QS)), s.values, color=BLUE, lw=2.2, marker="o", ms=3.5, label="originator", zorder=3)
            else:
                ax.axhline(1.0, color=GRAY, lw=1.2, ls="--")
            for k, (h_, gg) in enumerate(g[g.product_type == "biosimilar"].groupby("hcpcs")):
                s = gg.set_index("quarter")[col_name].reindex(QS); amp = gg.set_index("quarter").flag_amp_based.reindex(QS).astype("boolean").fillna(False).astype(bool)
                ax.plot(range(len(QS)), s.values, color=ORANGE, lw=1.1, alpha=0.8, marker="s", ms=2.8, label="biosimilar codes (one line each)" if k == 0 else None)
                if amp.any():
                    ax.scatter(np.array(range(len(QS)))[amp.values], s[amp].values, facecolor=SURF, edgecolor=ORANGE, s=22, zorder=4, linewidth=1.1)
            if r == 0: ax.set_title(c + (" (low-confidence)" if c == "pegfilgrastim" else ""), loc="left", fontsize=10, fontweight="bold", color=INK)
            if j == 0: ax.set_ylabel(ylab, fontsize=8, color=INK2)
            ax.set_xticks([X[q] for q in QS][::2]); ax.set_xticklabels([q[2:] for q in QS][::2], fontsize=7)
            if r == 0 and j == 0: handles = ax.get_legend_handles_labels()
            if r == 0: ax.text((X["2021Q4"] + X["2022Q4"]) / 2, 0.03, "2022Q1-Q3\nnot loaded", fontsize=6.5, color=INK2, ha="center", va="bottom", transform=ax.get_xaxis_transform())
    f2.suptitle(title, x=0.01, ha="left", fontsize=11, fontweight="bold", color=INK)
    f2.text(0.01, 0.945, "Quarters 2021Q1-Q4 and 2022Q4-2024Q4; the 2019-2020 files are pending. Hollow marker = AMP-based limit. Lines are not joined across the gap. Descriptive only.", fontsize=7.5, color=INK2)
    f2.legend(*handles, loc="lower center", ncol=2, frameon=False, fontsize=8.5, labelcolor=INK2)
    f2.tight_layout(rect=(0, 0.05, 1, 0.93)); f2.savefig(path, dpi=150, facecolor=SURF); plt.close(f2)


asp_fig(["bevacizumab", "rituximab"], FIG / figs["asp_core"], "ASP payment limits per unit: core Design 1 classes")
asp_fig(["trastuzumab", "infliximab", "filgrastim", "pegfilgrastim"], FIG / figs["asp_desc"], "ASP payment limits per unit: descriptive classes")
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 300)
print("\n== allowed per unit, pooled (selected years)")
print(w[w.year.isin([2013, 2016, 2019, 2020, 2022, 2024])][["drug_class", "year", "allowed_per_unit_originator", "allowed_per_unit_biosimilar", "biosimilar_over_originator"]].round(3).to_string(index=False))
print("\n== HHI units/spend (selected years)")
print(hh[hh.year.isin([2013, 2016, 2019, 2020, 2022, 2024])][["drug_class", "year", "products_with_units", "hhi_units", "hhi_spend", "largest_product", "largest_unit_share"]].round(3).to_string(index=False))
print("\n== originator-maker payments, mean $ per class doctor and share paid")
print(pay.pivot(index="outcome_year", columns="drug_class", values="mean_usd_per_class_doctor").round(1).to_string())
print(pay.pivot(index="outcome_year", columns="drug_class", values="total_usd").round(0).to_string())
print("\n== ASP ratio, selected quarters, by code")
print(a[a.product_type == "biosimilar"].pivot_table(index=["drug_class", "hcpcs"], columns="quarter", values="ratio_to_originator")[["2021Q1", "2021Q4", "2022Q4", "2023Q4", "2024Q4"]].round(2).to_string())
print("\n== originator limit per unit")
print(o.pivot(index="quarter", columns="drug_class", values="originator_limit_per_unit").round(2).to_string())
