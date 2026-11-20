"""Within-class comparison of biosimilar use by prior-year originator-maker payment group (descriptive; no tests, no p-values).
Input: data/analysis/doctor_class_year_20261118_pb (Purple Book family-rule table). Covered outcome years 2020-2024 only.
Groups per class-year: payment = 0 (own row, never mixed into quartiles); among doctors with payment > 0: bottom quartile (<= p25 of the
nonzero payments), top quartile (>= p75); the middle half is counted but not shown.
Measures: (1) unit-weighted biosimilar share = sum(biosimilar units) / sum(class units), i.e. doctor shares weighted by doctor units;
(2) simple mean of doctor shares; (3) any biosimilar use = share of doctors with biosimilar units > 0.
Writes NEW files only. Usage: python -I scripts/13_payment_within_class.py <project_root> <date> [table_folder]
   default table = doctor_class_year_20261118_pb (outcome years 2020-2024); e.g. doctor_class_year_20261120_pb covers outcome years 2016-2024; then figure files get a _<date> suffix"""
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

root, date = Path(sys.argv[1]).resolve(), sys.argv[2]
TAB = sys.argv[3] if len(sys.argv) > 3 else "doctor_class_year_20261118_pb"
FS = f"_{date}" if len(sys.argv) > 3 else ""
out_csv = root / f"outputs/tables/10_within_class_payment_comparison_{date}.csv"
figs = {"w": root / f"outputs/figures/10_within_class_unit_weighted_share_by_payment_group{FS}.png",
        "a": root / f"outputs/figures/10_within_class_any_biosimilar_use_by_payment_group{FS}.png"}
for p in [out_csv, *figs.values()]:
    if p.exists():
        sys.exit(f"{p} exists; refusing to overwrite")
d = pd.read_parquet(root / "data/analysis" / TAB)
d["year"] = d["year"].astype(int)
P = "payments_prior_year_from_originator_maker"
d = d[d.payments_prior_year_available & (d.units_total > 0)].copy()
print(f"rows used (covered outcome years {int(d.year.min())}-{int(d.year.max())}, units > 0):", len(d), "| years", [int(y) for y in sorted(d.year.unique())])
CLASSES = ["infliximab", "trastuzumab", "bevacizumab", "rituximab", "filgrastim", "pegfilgrastim"]
SMALL = 30
rows = []
for (cls, y), g in d.groupby(["drug_class", "year"]):
    nz = g[g[P] > 0]; z = g[g[P] == 0]
    p25, p75 = (nz[P].quantile(.25), nz[P].quantile(.75)) if len(nz) else (np.nan, np.nan)
    bot = nz[nz[P] <= p25]; top = nz[nz[P] >= p75]
    mid = len(nz) - len(bot) - len(top)
    for name, x in (("bottom_quartile_nonzero", bot), ("top_quartile_nonzero", top), ("zero_payment", z)):
        if not len(x):
            continue
        rows.append({"drug_class": cls, "year": y, "group": name, "doctors": len(x), "small_n_lt30": len(x) < SMALL,
                     "units_total": float(x.units_total.sum()), "unit_weighted_biosimilar_share": float(x.units_biosimilar.sum() / x.units_total.sum()),
                     "mean_doctor_biosimilar_share": float(x.biosimilar_share.mean()), "any_biosimilar_use": float((x.units_biosimilar > 0).mean()),
                     "payment_p25_nonzero": p25, "payment_p75_nonzero": p75,
                     "class_year_doctors": len(g), "class_year_nonzero_doctors": len(nz), "class_year_zero_doctors_dropped_from_quartiles": len(z),
                     "class_year_middle_half_not_shown": mid})
r = pd.DataFrame(rows)
r.to_csv(out_csv, index=False)

pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200)
drop = r.drop_duplicates(["drug_class", "year"]).groupby("drug_class")[["class_year_doctors", "class_year_nonzero_doctors", "class_year_zero_doctors_dropped_from_quartiles", "class_year_middle_half_not_shown"]].sum()
drop["share_zero_dropped"] = (drop.class_year_zero_doctors_dropped_from_quartiles / drop.class_year_doctors).round(3)
print(f"\n=== doctor-class-years by class ({int(d.year.min())}-{int(d.year.max())}): total / nonzero / zero (dropped from quartiles) / middle half"); print(drop.to_string())
for yr in (2020, 2024):
    t = r[r.year == yr].pivot(index="drug_class", columns="group", values=["doctors", "unit_weighted_biosimilar_share", "any_biosimilar_use"]).round(3)
    print(f"\n=== {yr}"); print(t.to_string())

# ---- figures (validated blue/orange, neutral gray for the zero group; marker shape also differs; hollow marker = fewer than 30 doctors)
INK, INK2, SURFACE, GRID = "#0b0b0b", "#52514e", "#fcfcfb", "#e3e2de"
STY = {"top_quartile_nonzero": ("#2a78d6", "o", "-", "top quartile of nonzero payments"), "bottom_quartile_nonzero": ("#eb6834", "s", "-", "bottom quartile of nonzero payments"),
       "zero_payment": ("#8a8985", "D", "--", "zero payment")}


def fig(metric, ylabel, title, path):
    f, axs = plt.subplots(2, 3, figsize=(11, 6.2), sharey=True, facecolor=SURFACE)
    for ax, cls in zip(axs.flat, CLASSES):
        ax.set_facecolor(SURFACE)
        ax.axvspan(2021.5, 2022.5, color=GRID, alpha=0.6, lw=0)
        for g, (col, mk, ls, lab) in STY.items():
            s = r[(r.drug_class == cls) & (r.group == g)].sort_values("year")
            if not len(s):
                continue
            ax.plot(s.year, s[metric], color=col, ls=ls, lw=1.8, label=lab)
            big = s[~s.small_n_lt30]; sm = s[s.small_n_lt30]
            ax.scatter(big.year, big[metric], color=col, marker=mk, s=28, zorder=3, edgecolor=SURFACE, linewidth=0.8)
            ax.scatter(sm.year, sm[metric], facecolor=SURFACE, edgecolor=col, marker=mk, s=30, zorder=3, linewidth=1.3)
        ax.set_title(cls, loc="left", fontsize=10, fontweight="bold", color=INK)
        ax.set_xticks(sorted(r.year.unique())); ax.set_ylim(-0.02, 1.02)
        ax.tick_params(colors=INK2, labelsize=8); ax.grid(axis="y", color=GRID, lw=0.7); ax.set_axisbelow(True)
        for sp in ("top", "right", "left"):
            ax.spines[sp].set_visible(False)
        ax.spines["bottom"].set_color(GRID)
        n24 = r[(r.drug_class == cls) & (r.year == 2024)].set_index("group").doctors
        ax.set_xlabel("2024 doctors: " + ", ".join(f"{k.split('_')[0]} {int(v)}" for k, v in n24.items()), fontsize=7, color=INK2, labelpad=3)
    for ax in axs[:, 0]:
        ax.set_ylabel(ylabel, fontsize=8, color=INK2)
    h, l = axs.flat[0].get_legend_handles_labels()
    f.legend(h, l, loc="lower center", ncol=3, frameon=False, fontsize=8.5, labelcolor=INK2)
    f.suptitle(title, x=0.01, ha="left", fontsize=11.5, fontweight="bold", color=INK)
    f.text(0.01, 0.945, "Prior-year payments from the originator side (Purple Book family rule). Hollow marker = fewer than 30 doctors. Shaded = 2022 transition year. Descriptive only.",
           fontsize=7.5, color=INK2, ha="left")
    f.tight_layout(rect=(0, 0.05, 1, 0.93))
    f.savefig(path, dpi=150, facecolor=SURFACE)
    plt.close(f)


fig("unit_weighted_biosimilar_share", "biosimilar units / class units", "Biosimilar share by payment group, within class (unit-weighted)", figs["w"])
fig("any_biosimilar_use", "share of doctors with any biosimilar units", "Any biosimilar use by payment group, within class", figs["a"])
print("\nwrote", out_csv.name, [p.name for p in figs.values()])
