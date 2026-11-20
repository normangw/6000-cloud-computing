"""ASP trajectory 2019Q1-2024Q4 (descriptive; aggregates only; pandas + matplotlib; `python -I`). Input: asp_quarterly_20261120_pb_2019_2024 (continuous 24 quarters) and lookup_class_codes.
Per class and quarter: originator payment limit and each biosimilar limit per CONVERTED billing unit (limit / unit_multiplier, so J2505 quoted per 6 mg is divided by 12 to the 0.5 mg unit),
and the biosimilar / originator ratio; plus a ratio summary at 2019Q4, 2020Q4, 2021Q4, 2022Q4, 2024Q4. NEW files with the _2019on suffix; the 2021+ files are kept.
Usage: python -I scripts/30_asp_trajectory_2019on.py <project_root> <date>"""
import sys
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

root, date = Path(sys.argv[1]).resolve(), sys.argv[2]
T, FIG, A = root / "outputs/tables", root / "outputs/figures", root / "data/analysis"
o = {"csv": T / f"13_asp_trajectory_by_code_quarter_{date}_2019on.csv", "ratio": T / f"13_asp_ratio_by_class_selected_quarters_{date}_2019on.csv",
     "core": FIG / f"13_asp_trajectory_core_{date}_2019on.png", "desc": FIG / f"13_asp_trajectory_descriptive_{date}_2019on.png"}
for p in o.values():
    if p.exists():
        sys.exit(f"{p} exists; refusing to overwrite")
lk = pd.read_parquet(A / "lookup_class_codes")[["hcpcs", "brand_name", "unit_multiplier"]]
a = pd.read_parquet(A / "asp_quarterly_20261120_pb_2019_2024"); a = a[a.drug_class.notna()].merge(lk, on="hcpcs", how="left")
a["limit_per_unit"] = a.payment_limit / a.unit_multiplier
assert a[a.product_type == "originator"].groupby(["drug_class", "quarter"]).hcpcs.nunique().max() == 1
og = a[a.product_type == "originator"].set_index(["drug_class", "quarter"]).limit_per_unit.rename("originator_limit_per_unit")
a = a.merge(og.reset_index(), on=["drug_class", "quarter"], how="left"); a["ratio_to_originator"] = a.limit_per_unit / a.originator_limit_per_unit
a[["drug_class", "product_type", "hcpcs", "brand_name", "quarter", "payment_limit", "dosage", "unit_multiplier", "limit_per_unit", "originator_limit_per_unit", "ratio_to_originator", "flag_amp_based", "flag_8pct", "flag_lesser_of"]
  ].sort_values(["drug_class", "hcpcs", "quarter"]).to_csv(o["csv"], index=False)
j = a[a.hcpcs == "J2505"][["quarter", "payment_limit", "limit_per_unit"]].sort_values("quarter"); print("J2505 limit per 6 mg -> per 0.5 mg unit (x1/12):"); print(j.round(3).to_string(index=False))
print("pegfilgrastim originator limit per unit around the code switch:", a[(a.drug_class == "pegfilgrastim") & (a.product_type == "originator")].sort_values("quarter").set_index("quarter").limit_per_unit.round(2).loc["2021Q3":"2023Q1"].to_dict())
SEL = ["2019Q4", "2020Q4", "2021Q4", "2022Q4", "2024Q4"]; CLASSES = ["bevacizumab", "rituximab", "trastuzumab", "infliximab", "filgrastim", "pegfilgrastim"]
rows = []
for c in CLASSES:
    for q in SEL:
        g = a[(a.drug_class == c) & (a.product_type == "biosimilar") & (a.quarter == q)]
        rows.append({"drug_class": c, "quarter": q, "originator_limit_per_unit": g.originator_limit_per_unit.iloc[0] if len(g) else a[(a.drug_class == c) & (a.product_type == "originator") & (a.quarter == q)].limit_per_unit.iloc[0],
                     "biosimilar_codes_with_limit": len(g), "ratio_mean_of_codes": g.ratio_to_originator.mean() if len(g) else np.nan, "ratio_min": g.ratio_to_originator.min() if len(g) else np.nan, "ratio_max": g.ratio_to_originator.max() if len(g) else np.nan})
rt = pd.DataFrame(rows); rt.to_csv(o["ratio"], index=False)
pd.set_option("display.width", 250)
print(rt.pivot(index="drug_class", columns="quarter", values="ratio_mean_of_codes")[SEL].round(2).to_string()); print(rt.pivot(index="drug_class", columns="quarter", values="biosimilar_codes_with_limit")[SEL].to_string())
print(rt.pivot(index="drug_class", columns="quarter", values="ratio_min")[SEL].round(2).to_string()); print(rt.pivot(index="drug_class", columns="quarter", values="ratio_max")[SEL].round(2).to_string())
print(rt.pivot(index="drug_class", columns="quarter", values="originator_limit_per_unit")[SEL].round(2).to_string())
INK, INK2, SURF, GRID, BLUE, ORANGE, GRAY = "#0b0b0b", "#52514e", "#fcfcfb", "#e3e2de", "#2a78d6", "#eb6834", "#8a8985"
QS = [f"{y}Q{q}" for y in range(2019, 2025) for q in range(1, 5)]; X = {q: i for i, q in enumerate(QS)}


def style(ax):
    ax.set_facecolor(SURF)
    for s in ("top", "right", "left"): ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(GRID); ax.grid(axis="y", color=GRID, lw=0.7); ax.set_axisbelow(True); ax.tick_params(colors=INK2, labelsize=7.5)


def fig(classes, path, title):
    w = 5.6 * len(classes) if len(classes) < 3 else 3.8 * len(classes)
    f, axs = plt.subplots(2, len(classes), figsize=(w, 6.6), sharex=True, facecolor=SURF, squeeze=False)
    handles = None
    for jx, c in enumerate(classes):
        g = a[a.drug_class == c]
        for r, (col, yl) in enumerate((("limit_per_unit", "payment limit per billing unit ($)"), ("ratio_to_originator", "biosimilar limit / originator limit"))):
            ax = axs[r, jx]; style(ax)
            if r == 0:
                s = g[g.product_type == "originator"].groupby("quarter")[col].mean().reindex(QS)
                ax.plot(range(len(QS)), s.values, color=BLUE, lw=2.2, marker="o", ms=3, label="originator", zorder=3)
            else:
                ax.axhline(1.0, color=GRAY, lw=1.2, ls="--")
            for k, (_, gg) in enumerate(g[g.product_type == "biosimilar"].groupby("hcpcs")):
                s = gg.set_index("quarter")[col].reindex(QS); amp = gg.set_index("quarter").flag_amp_based.reindex(QS).astype("boolean").fillna(False).astype(bool)
                ax.plot(range(len(QS)), s.values, color=ORANGE, lw=1.1, alpha=0.8, marker="s", ms=2.5, label="biosimilar codes (one line each)" if k == 0 else None)
                if amp.any(): ax.scatter(np.arange(len(QS))[amp.values], s[amp].values, facecolor=SURF, edgecolor=ORANGE, s=20, zorder=4, linewidth=1.1)
            ax.axvline(X["2022Q4"] - 0.5, color=GRID, lw=1.5); ax.axvline(X["2022Q3"] + 0.5 - 1, color=GRID, lw=0)
            if r == 0: ax.set_title(c + (" (low-confidence)" if c == "pegfilgrastim" else ""), loc="left", fontsize=10, fontweight="bold", color=INK)
            if jx == 0: ax.set_ylabel(yl, fontsize=8, color=INK2)
            ax.set_xticks(range(0, len(QS), 4)); ax.set_xticklabels([QS[i][2:] for i in range(0, len(QS), 4)], fontsize=7)
            if r == 0 and jx == 0: handles = ax.get_legend_handles_labels()
    f.legend(*handles, loc="lower center", ncol=2, frameon=False, fontsize=8.5, labelcolor=INK2)
    f.suptitle(title, x=0.01, ha="left", fontsize=11, fontweight="bold", color=INK)
    f.text(0.01, 0.945, "24 quarters, no gap (2022Q1-Q3 added 2026-11-20; vertical line = 2022Q4, start of the earlier series). Per converted unit (J2505 / 12). Hollow marker = AMP-based. Descriptive only.", fontsize=7.2, color=INK2)
    f.tight_layout(rect=(0, 0.05, 1, 0.93)); f.savefig(path, dpi=150, facecolor=SURF); plt.close(f)


fig(["bevacizumab", "rituximab"], o["core"], "ASP payment limits per unit, 2019Q1-2024Q4: core Design 1 classes")
fig(["trastuzumab", "infliximab", "filgrastim", "pegfilgrastim"], o["desc"], "ASP payment limits per unit, 2019Q1-2024Q4: descriptive classes")
