"""Figure 08 (top vs bottom payment group, classes pooled) rebuilt from doctor_class_year_20261120_pb for outcome years 2016-2024, plus the numbers
behind four one-pager paragraphs, old (20261118_pb / original tables, 2020-2024) vs new (20261120_pb). Descriptive only; pandas + matplotlib; `python -I`.
Same grouping rule as eda.outcome_preview: top = payment > 0 and >= p75 within class-year; bottom = payment <= p25 (zeros included); middle not shown.
Writes NEW files only (suffix _<date>). Usage: python -I scripts/21_fig08_and_numbers.py <project_root> <date>"""
import sys
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

root, date = Path(sys.argv[1]).resolve(), sys.argv[2]
T, FIG, A = root / "outputs/tables", root / "outputs/figures", root / "data/analysis"
outs = {"pooled": T / f"08_mean_biosimilar_share_top_vs_bottom_payment_quartile_{date}.csv", "byclass": T / f"08_biosimilar_share_top_vs_bottom_by_class_year_{date}.csv",
        "fig": FIG / f"08_biosimilar_share_by_payment_quartile_{date}.png", "cmp": T / f"onepager_paragraph_numbers_old_vs_new_{date}.csv"}
for p in outs.values():
    if p.exists():
        sys.exit(f"{p} exists; refusing to overwrite")
P = "payments_prior_year_from_originator_maker"
COLS = ["npi", "drug_class", "year", "units_total", "biosimilar_share", "payments_prior_year_available", P]


def load(name):
    d = pd.read_parquet(A / name, columns=COLS); d["year"] = d.year.astype(int); return d


new, old = load("doctor_class_year_20261120_pb"), load("doctor_class_year_20261118_pb")
prov = load("doctor_class_year")  # original table: provisional Open Payments-name lookup, Open Payments 2019-2024
# ---------- figure 08 (new table)
x = new.dropna(subset=[P]).copy()
g = x.groupby(["drug_class", "year"])[P]
x["p25"], x["p75"] = g.transform(lambda s: s.quantile(.25)), g.transform(lambda s: s.quantile(.75))
x["grp"] = np.where((x[P] > 0) & (x[P] >= x.p75), "top", np.where(x[P] <= x.p25, "bottom", "middle"))
tab = x[x.grp != "middle"].groupby(["year", "grp"]).agg(doctor_class_rows=("npi", "size"), mean_biosimilar_share=("biosimilar_share", "mean")).reset_index()
tab.to_csv(outs["pooled"], index=False)
bc = (x[x.grp != "middle"].groupby(["drug_class", "year", "grp"]).agg(doctor_class_rows=("npi", "size"), mean_biosimilar_share=("biosimilar_share", "mean"))
      .reset_index().pivot(index=["drug_class", "year"], columns="grp", values=["doctor_class_rows", "mean_biosimilar_share"]))
bc.columns = [f"{a}_{b}" for a, b in bc.columns]; bc.reset_index().to_csv(outs["byclass"], index=False)
INK, INK2, SURFACE, GRID = "#0b0b0b", "#52514e", "#fcfcfb", "#e3e2de"
fig, ax = plt.subplots(figsize=(7.5, 4.4), facecolor=SURFACE); ax.set_facecolor(SURFACE)
for gname, col in (("top", "#2a78d6"), ("bottom", "#eb6834")):
    t = tab[tab.grp == gname]
    ax.plot(t.year, t.mean_biosimilar_share, color=col, marker="o", lw=2,
            label=f"{gname}: prior-year payments from originator maker ({'above 75th pct, >$0' if gname == 'top' else 'at or below 25th pct'})")
ax.axvspan(2021.5, 2022.5, color=GRID, alpha=0.6, lw=0)
ax.text(2022, ax.get_ylim()[0] + 0.01, "2022\ntransition", fontsize=7, color=INK2, ha="center")
for s in ("top", "right"): ax.spines[s].set_visible(False)
for s in ("left", "bottom"): ax.spines[s].set_color(GRID)
ax.grid(axis="y", color=GRID, lw=0.6); ax.tick_params(colors=INK2, labelsize=8)
ax.set_title("Biosimilar share, top vs bottom payment group, outcome years 2016-2024", loc="left", fontsize=10, color=INK, fontweight="bold")
ax.set_xlabel("Outcome year (prior-year payments; 2021 uses 2020 COVID-dip payments). Pooled, descriptive.", color=INK2, fontsize=8.5); ax.set_ylabel("Mean doctor biosimilar share", color=INK2, fontsize=9)
ax.set_xticks(sorted(tab.year.unique())); ax.legend(frameon=False, fontsize=8, labelcolor=INK2, loc="upper left")
fig.tight_layout(); fig.savefig(outs["fig"], dpi=150, facecolor=SURFACE); plt.close(fig)
# check: 2020-2024 pooled values equal the old 08 table
o8 = pd.read_csv(T / "08_mean_biosimilar_share_top_vs_bottom_payment_quartile.csv")
m = o8.merge(tab, on=["year", "grp"], suffixes=("_old", "_new"))
print("08 pooled 2020-2024: rows compared", len(m), "max abs diff share", float((m.mean_biosimilar_share_old - m.mean_biosimilar_share_new).abs().max()), "| rows equal", bool((m.doctor_class_rows_old == m.doctor_class_rows_new).all()))
print("08 new pooled years", sorted(tab.year.unique()))
# ---------- paragraph numbers
rows = []


def add(par, item, old_v, new_v, note=""):
    rows.append({"paragraph": par, "item": item, "old": old_v, "new": new_v, "note": note})


def zero_share(d, y0):
    c = d[d.payments_prior_year_available & (d.units_total > 0) & (d.year >= y0)]
    return c.groupby("drug_class")[P].apply(lambda s: (s == 0).mean())


z_old, z_new20, z_new16 = zero_share(old, 2020), zero_share(new, 2020), zero_share(new, 2016)
for c in z_old.index:
    add("zero-payment share (doctor-class-years with $0 from originator side, units>0)", c, round(z_old[c], 3), round(z_new16[c], 3), f"old = 2020-2024 on 20261118_pb; new = 2016-2024; new table restricted to 2020-2024 = {z_new20[c]:.3f}")
add("zero-payment share", "range over classes", f"{z_old.min():.3f} to {z_old.max():.3f}", f"{z_new16.min():.3f} to {z_new16.max():.3f}", "2020-2024 vs 2016-2024")
wc_o = pd.read_csv(T / "10_within_class_payment_comparison_20261118.csv"); wc_n = pd.read_csv(T / "10_within_class_payment_comparison_20261120.csv")
for y in (2020, 2024):
    for c in sorted(wc_n.drug_class.unique()):
        for gname in ("top_quartile_nonzero", "bottom_quartile_nonzero", "zero_payment"):
            a = wc_o[(wc_o.drug_class == c) & (wc_o.year == y) & (wc_o.group == gname)].unit_weighted_biosimilar_share
            b = wc_n[(wc_n.drug_class == c) & (wc_n.year == y) & (wc_n.group == gname)].unit_weighted_biosimilar_share
            add("payment-group comparison (unit-weighted biosimilar share)", f"{c} {y} {gname}", round(float(a.iloc[0]), 3) if len(a) else None, round(float(b.iloc[0]), 3) if len(b) else None, "20261118 vs 20261120 within-class CSV")


def nz(d, c, y0):
    s = d[d.payments_prior_year_available & (d.year >= y0) & (d.drug_class == c)][P]
    return (s > 0).mean()


for c in ("filgrastim", "rituximab"):
    add("Amgen / family-rule shift (share of class-years with prior-year originator-side payment > 0)", c, f"provisional {nz(prov, c, 2020):.3f} -> 20261118_pb {nz(old, c, 2020):.3f}", f"20261120_pb 2020-2024 {nz(new, c, 2020):.3f}; 2016-2024 {nz(new, c, 2016):.3f}",
        "before/after of the lookup change exists only for 2020-2024 (the provisional table has no 2016-2019 payments)")
mt = pd.read_csv(T / "qa_match_partb_openpayments_20261120_pb.csv").dropna(subset=["match_rate"])
add("Payments are widespread (share of class doctors with a payment row)", "range and years", "79.5% (2020) to 88.7% (2023), 2019-2024", f"{mt.match_rate.min():.3f} ({int(mt.loc[mt.match_rate.idxmin(), 'year'])}) to {mt.match_rate.max():.3f} ({int(mt.loc[mt.match_rate.idxmax(), 'year'])}), {int(mt.year.min())}-{int(mt.year.max())}", "from qa_match_partb_openpayments_20261120_pb.csv")
c = pd.DataFrame(rows); c.to_csv(outs["cmp"], index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 90); pd.set_option("display.max_rows", 200)
print(c[~c.paragraph.str.startswith("payment-group")].to_string(index=False))
pg = c[c.paragraph.str.startswith("payment-group")]
print("payment-group rows", len(pg), "| identical old vs new:", int((pg.old == pg.new).sum()))
