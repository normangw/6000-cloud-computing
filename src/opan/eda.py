"""Descriptive EDA (no estimates, no tests). Tables -> outputs/tables, figures -> outputs/figures (150 dpi).

Reads small tables with pandas; the heavy passes (Open Payments, full Part B files) were done in Spark.
"""
from __future__ import annotations

import glob
import os
import re
from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from . import classes, config  # noqa: E402

ROOT = Path(config.base())
T = ROOT / "outputs/tables"
FIG = ROOT / "outputs/figures"
T.mkdir(parents=True, exist_ok=True)
FIG.mkdir(parents=True, exist_ok=True)
INK, INK2, SURFACE, GRID = "#0b0b0b", "#52514e", "#fcfcfb", "#e3e2de"
# fixed class -> color/marker (validated categorical slots 1-6, light mode); color follows the entity
CLASS_STYLE = {
    "infliximab": ("#2a78d6", "o"), "trastuzumab": ("#eb6834", "s"), "bevacizumab": ("#1baf7a", "^"),
    "rituximab": ("#eda100", "D"), "filgrastim": ("#e87ba4", "v"), "pegfilgrastim": ("#008300", "P"),
}
CLASSES = list(CLASS_STYLE)
YEARS = list(range(2016, 2025))


def style_ax(ax, title=None, xlabel=None, ylabel=None):
    ax.set_facecolor(SURFACE)
    ax.figure.set_facecolor(SURFACE)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(GRID)
    ax.grid(axis="y", color=GRID, lw=0.6)
    ax.tick_params(colors=INK2, labelsize=8)
    if title:
        ax.set_title(title, loc="left", fontsize=10, color=INK, fontweight="bold")
    if xlabel:
        ax.set_xlabel(xlabel, color=INK2, fontsize=9)
    if ylabel:
        ax.set_ylabel(ylabel, color=INK2, fontsize=9)


def save(fig, name):
    fig.tight_layout()
    fig.savefig(FIG / name, dpi=150, facecolor=SURFACE)
    plt.close(fig)
    return name


def read_analysis(name):
    if name == "doctor_class_year":   # OPAN_DCY=doctor_class_year_20261118_pb selects the rebuilt table (default: original)
        name = os.environ.get("OPAN_DCY", name)
    return pd.read_parquet(ROOT / "data/analysis" / name)


def wr(df, name, index=False):
    df.to_csv(T / name, index=index)
    return df


# ------------------------------------------------------------------ 1. inventory
def inventory() -> pd.DataFrame:
    rt = pd.read_csv(T / "op_runtime.csv") if (T / "op_runtime.csv").exists() else pd.DataFrame()
    rows = []
    for f in sorted(glob.glob(str(ROOT / "raw/partb_api/partb_class_20*.parquet"))):
        d = pd.read_parquet(f)
        rows.append(("Part B by Provider and Service (class-code rows via API)", int(d.year.iloc[0]), len(d), d.shape[1] - 1,
                     Path(f).stat().st_size, datetime.fromtimestamp(Path(f).stat().st_mtime).date().isoformat(), "33 class codes only"))
    for f in sorted(glob.glob(str(T / "partb_quality_20[0-9][0-9].csv"))):
        q = pd.read_csv(f).iloc[0]
        sz = rt[(rt.year == q.year) & (rt.step == "partb_download")].bytes
        rows.append(("Part B by Provider and Service (full yearly file, profiled then deleted)", int(q.year), int(q.rows), int(q.columns),
                     int(sz.iloc[0]) if len(sz) else None, datetime.fromtimestamp(Path(f).stat().st_mtime).date().isoformat(), "all HCPCS, all provider types"))
    for f in sorted(glob.glob(str(ROOT / "raw/partb_api_alldrugs/*.parquet"))):
        d = pd.read_parquet(f)
        rows.append(("Part B all individual drug rows (API, for ASP match)", int(d.year.iloc[0]), len(d), d.shape[1] - 1,
                     Path(f).stat().st_size, datetime.fromtimestamp(Path(f).stat().st_mtime).date().isoformat(), "HCPCS_Drug_Ind=Y, Ent_Cd=I"))
    for f in sorted(glob.glob(str(T / "op_20*_summary.csv"))):
        s = pd.read_csv(f).iloc[0]
        y = int(s.year)
        sz = rt[(rt.year == y) & (rt.step == "csv_to_parquet")].bytes
        pq = ROOT / f"data/interim/op_{y}/full.parquet"
        rows.append(("Open Payments general payments", y, int(s.rows), 91, int(sz.iloc[0]) if len(sz) else None,
                     datetime.fromtimestamp(pq.stat().st_mtime).date().isoformat() if pq.exists() else None,
                     "CSV size shown; 31 columns kept"))
    rows.append(("Covered Recipient Profile Supplement", "2026 release", None, 32, 404839303, None, "header read only (curl -r), not downloaded or loaded; rows unknown"))
    asp = pd.read_parquet(ROOT / "outputs/asp_all.parquet")
    qdir = {"2022Q4": "october-2022", "2023Q1": "january-2023", "2023Q2": "april-2023", "2023Q3": "july-2023", "2023Q4": "october-2023",
            "2024Q1": "january-2024", "2024Q2": "april-2024", "2024Q3": "july-2024", "2024Q4": "october-2024"}
    for q, g in asp.groupby("quarter"):
        z = glob.glob(str(ROOT / f"raw/asp_{qdir[q]}/*.zip"))
        zp = Path(z[0]) if z else None
        rows.append(("ASP pricing file", q, len(g), 10, zp.stat().st_size if zp else None,
                     datetime.fromtimestamp(zp.stat().st_mtime).date().isoformat() if zp else None, g.source_file.iloc[0]))
    inv = pd.DataFrame(rows, columns=["source", "year_or_quarter", "rows", "columns", "size_bytes", "download_date", "note"])
    return wr(inv, "01_data_inventory.csv")


# ------------------------------------------------------------------ 2. Part B quality
def partb_quality() -> dict:
    out = {}
    q = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(str(T / "partb_quality_20[0-9][0-9].csv")))]) if glob.glob(str(T / "partb_quality_20[0-9][0-9].csv")) else pd.DataFrame()
    if len(q):
        out["quality"] = wr(q.sort_values("year"), "02_partb_quality_by_year.csv")
        m = pd.concat([pd.read_csv(f).assign(year=int(re.search(r"_(\d{4})_", f).group(1))) for f in sorted(glob.glob(str(T / "partb_quality_*_missing.csv")))])
        out["missing"] = wr(m.pivot(index="column", columns="year", values="missing_share"), "02_partb_missing_share_by_column.csv", index=True)
        b = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(str(T / "partb_quality_*_benes_summary.csv")))])
        out["benes"] = wr(b.sort_values("year"), "02_partb_tot_benes_summary.csv")
        h = pd.concat([pd.read_csv(f).assign(year=int(re.search(r"_(\d{4})_", f).group(1))) for f in sorted(glob.glob(str(T / "partb_quality_*_benes_hist.csv")))])
        wr(h, "02_partb_tot_benes_hist_by_year.csv")
        fig, ax = plt.subplots(figsize=(7, 3.6))
        for y, g in h.groupby("year"):
            g = g[g.benes <= 30]
            ax.plot(g.benes, g.share_of_rows * 100, lw=1.2, color="#2a78d6" if y == 2024 else "#b9b8b3", label=str(y) if y in (2016, 2024) else None)
        ax.axvline(11, color=INK2, lw=0.8, ls="--")
        ax.text(11.3, ax.get_ylim()[1] * 0.92, "11 beneficiaries", fontsize=8, color=INK2)
        style_ax(ax, "Part B rows by number of beneficiaries (Tot_Benes)", "Tot_Benes (beneficiaries per provider-service row)", "% of all rows")
        ax.legend(frameon=False, fontsize=8, labelcolor=INK2)
        out["fig_benes"] = save(fig, "02_partb_tot_benes_distribution.png")
    # class-level units and allowed amount summaries
    pb = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(str(ROOT / "raw/partb_api/partb_class_20*.parquet")))])
    lk = classes.lookup()[["hcpcs", "drug_class", "product_type", "unit_multiplier"]]
    pb = pb[(pb.Rndrng_Prvdr_Ent_Cd == "I")].merge(lk, left_on="HCPCS_Cd", right_on="hcpcs")
    pb = pb[pb.year >= 2016]
    pb["allowed_per_converted_unit"] = pb.Avg_Mdcr_Alowd_Amt / pb.unit_multiplier
    f = lambda s: pd.Series({"rows": len(s), "mean": s.mean(), "p10": s.quantile(.1), "median": s.median(), "p90": s.quantile(.9), "p99": s.quantile(.99), "max": s.max()})
    a = pb.groupby(["drug_class", "product_type"]).Tot_Srvcs.apply(f).unstack().reset_index()
    b = pb.groupby(["drug_class", "product_type"]).Avg_Mdcr_Alowd_Amt.apply(f).unstack().reset_index()
    out["srvcs"] = wr(a, "02_class_tot_srvcs_summary.csv")
    out["allowed"] = wr(b, "02_class_avg_allowed_amt_summary.csv")
    out["class_benes"] = wr(pb.groupby("drug_class").Tot_Benes.agg(["count", "min", "median", lambda s: (s <= 11).mean(), lambda s: (s <= 15).mean()]).rename(
        columns={"<lambda_0>": "share_rows_le_11", "<lambda_1>": "share_rows_le_15"}).reset_index(), "02_class_tot_benes_summary.csv")
    return out


# ------------------------------------------------------------------ 3. drug classes
def drug_classes() -> dict:
    cy = read_analysis("class_year")
    prod = read_analysis("product_year")
    cy = cy[cy.year >= 2016].sort_values(["drug_class", "year"])
    cols = ["drug_class", "year", "doctors", "units_originator", "units_biosimilar", "units_total", "spend_estimate", "originator_share", "biosimilar_share"]
    out = {"class_year": wr(cy[cols], "03_class_year_summary.csv")}
    first = (prod[prod.units > 0].groupby(["drug_class", "hcpcs", "product_type"]).year.min().rename("first_year_nonzero_units").reset_index())
    out["first_year"] = wr(first.sort_values(["drug_class", "first_year_nonzero_units", "hcpcs"]), "03_first_year_nonzero_units.csv")
    pt = cy.pivot(index="drug_class", columns="year", values="biosimilar_share").round(3)
    out["pretrend"] = wr(pt, "03_pretrend_biosimilar_share.csv", index=True)
    fig, ax = plt.subplots(figsize=(7.4, 4.4))
    for c in CLASSES:
        g = cy[cy.drug_class == c]
        col, mk = CLASS_STYLE[c]
        ax.plot(g.year, g.biosimilar_share, color=col, marker=mk, ms=5, lw=2, label=c + (" (low-confidence prices)" if c == "pegfilgrastim" else ""))
    ax.axvline(2022, color=INK2, lw=0.9, ls="--")
    ax.text(2022.05, 0.02, "2022: ASP+8% change (Oct 1)", fontsize=8, color=INK2)
    ax.set_ylim(0, 1.02)
    style_ax(ax, "Biosimilar share of class units by year (individual providers)", "Year", "Biosimilar units / all class units")
    ax.legend(frameon=False, fontsize=8, ncol=2, loc="upper left", labelcolor=INK2)
    out["fig"] = save(fig, "03_biosimilar_share_by_class_year.png")
    return out


# ------------------------------------------------------------------ 4. ASP
def asp() -> dict:
    a = read_analysis("asp_quarterly")
    lk = classes.lookup()
    cls = a[a.drug_class.notna()].copy()
    out = {}
    pl = cls.pivot_table(index=["drug_class", "product_type", "hcpcs"], columns="quarter", values="payment_limit", aggfunc="first")
    out["limits"] = wr(pl.reset_index(), "04_asp_payment_limit_by_quarter.csv")
    cls["flag"] = np.where(cls.flag_amp_based, "AMP-based", np.where(cls.flag_8pct, "8% add-on", np.where(cls.flag_lesser_of, "lesser-of", "no flag")))
    fl = cls.pivot_table(index=["drug_class", "product_type", "hcpcs"], columns="quarter", values="flag", aggfunc="first")
    out["flags"] = wr(fl.reset_index(), "04_asp_flags_by_quarter.csv")
    chg = []
    for k, r in fl.iterrows():
        v = [x for x in r.tolist() if isinstance(x, str)]
        if len(set(v)) > 1:
            chg.append({"drug_class": k[0], "hcpcs": k[2], "flag_sequence": " | ".join(f"{q}:{x}" for q, x in zip(fl.columns, r.tolist()) if isinstance(x, str))})
    out["changes"] = wr(pd.DataFrame(chg), "04_asp_flag_changes.csv")
    sp = cls.pivot_table(index=["drug_class", "product_type", "hcpcs"], columns="quarter", values="spread_per_unit", aggfunc="first")
    out["spread"] = wr(sp.reset_index(), "04_asp_spread_per_unit_by_quarter.csv")
    prod = read_analysis("product_year")
    inten = (prod[prod.product_type == "originator"].groupby("drug_class").agg(design2_intensity=("design2_intensity", "first")).reset_index())
    o22 = cls[(cls.product_type == "originator") & (cls.quarter == "2022Q4")][["drug_class", "hcpcs", "payment_limit", "dosage"]]
    inten = o22.merge(inten, on="drug_class")
    inten["add_on_6pct_per_unit"] = inten.payment_limit * 6 / 106
    inten["confidence"] = np.where(inten.drug_class == "pegfilgrastim", "LOW (unstable limits; excluded from Design 2)", "ok")
    inten.loc[inten.drug_class == "pegfilgrastim", "design2_intensity_if_computed"] = 0.02 * inten.payment_limit / 1.06
    out["intensity"] = wr(inten, "04_design2_intensity_by_class.csv")
    # implausible limits
    flags = []
    p = pl.copy()
    qoq = p.pct_change(axis=1).stack().rename("qoq_change").reset_index()
    for _, r in qoq[qoq.qoq_change.abs() > 0.4].iterrows():
        flags.append({"drug_class": r.drug_class, "hcpcs": r.hcpcs, "quarter": r.quarter, "issue": f"limit changed {r.qoq_change:+.0%} vs prior quarter"})
    for c in CLASSES:
        o = lk[(lk.drug_class == c) & (lk.product_type == "originator") & ~lk.is_legacy].hcpcs.iloc[0]
        for h in lk[(lk.drug_class == c) & (lk.product_type == "biosimilar")].hcpcs:
            if h in p.index.get_level_values("hcpcs") and o in p.index.get_level_values("hcpcs"):
                r = p.xs(h, level="hcpcs").iloc[0] / p.xs(o, level="hcpcs").iloc[0]
                for q, v in r.items():
                    if v > 1.0:
                        flags.append({"drug_class": c, "hcpcs": h, "quarter": q, "issue": f"biosimilar limit is {v:.2f}x the originator limit"})
    out["implausible"] = wr(pd.DataFrame(flags), "04_asp_implausible_limits.csv")
    # figure: originator and biosimilar limits per class (small multiples, own y-scale: units differ)
    fig, axes = plt.subplots(2, 3, figsize=(10, 5.6))
    qs = sorted(cls.quarter.unique())
    for ax, c in zip(axes.ravel(), CLASSES):
        g = cls[cls.drug_class == c]
        for h, s in g.groupby("hcpcs"):
            s = s.sort_values("quarter")
            og = s.product_type.iloc[0] == "originator"
            ax.plot(s.quarter, s.payment_limit, color=CLASS_STYLE[c][0] if og else "#9a9993", lw=2.2 if og else 1.0, marker="o" if og else None, ms=3.5)
        style_ax(ax, c + (" (low confidence)" if c == "pegfilgrastim" else ""), None, f"limit per {classes.lookup().query('drug_class==@c').billing_unit.iloc[0]}")
        ax.set_xticks(range(len(qs)))
        ax.set_xticklabels([q[2:] for q in qs], rotation=60, fontsize=7)
    fig.suptitle("ASP payment limit per billing unit, Oct 2022 to Oct 2024 (color = originator, gray = biosimilars)", fontsize=10, color=INK, x=0.01, ha="left")
    out["fig"] = save(fig, "04_asp_limits_by_class.png")
    return out


# ------------------------------------------------------------------ 5. Open Payments
def _years_loaded():
    return sorted(int(re.search(r"op_(\d{4})_summary", f).group(1)) for f in glob.glob(str(T / "op_20*_summary.csv")))


def openpayments() -> dict:
    ys = _years_loaded()
    out = {"years": ys}
    s = pd.concat([pd.read_csv(T / f"op_{y}_summary.csv") for y in ys])
    cls_npis = pd.read_parquet(ROOT / "data/interim/class_npis.parquet")
    share = []
    pbq = {y: pd.read_parquet(ROOT / f"raw/partb_api/partb_class_{y}.parquet", columns=["Rndrng_NPI", "Rndrng_Prvdr_Ent_Cd"]) for y in ys if (ROOT / f"raw/partb_api/partb_class_{y}.parquet").exists()}
    for y in ys:
        cp = ROOT / f"data/interim/op_class_{y}.parquet"
        if y in pbq and cp.exists():
            ind = set(pbq[y][pbq[y].Rndrng_Prvdr_Ent_Cd == "I"].Rndrng_NPI)
            paid = set(pd.read_parquet(cp, columns=["npi"]).npi.dropna())
            share.append({"year": y, "class_npis_in_part_b": len(ind), "with_any_payment_same_year": len(ind & paid), "share_with_any_payment": len(ind & paid) / len(ind)})
    s = s.merge(pd.DataFrame(share), on="year", how="left")
    out["summary"] = wr(s, "05_op_summary_by_year.csv")
    nat = pd.concat([pd.read_csv(T / f"op_{y}_by_nature.csv").assign(year=y) for y in ys])
    out["nature"] = wr(nat, "05_op_by_nature_all_years.csv")
    top = pd.concat([pd.read_csv(T / f"op_{y}_top15_manufacturers.csv").assign(year=y) for y in ys])
    out["top15"] = wr(top, "05_op_top15_manufacturers_all_years.csv")
    ctx = pd.concat([pd.read_csv(T / f"op_{y}_contextual.csv") for y in ys])
    out["contextual"] = wr(ctx, "05_op_contextual_information.csv")
    named = pd.concat([pd.read_csv(T / f"op_{y}_class_drug_naming.csv") for y in ys])
    named["share_rows"] = named.rows_naming_class_drug / s.set_index("year").rows.reindex(named.year).values
    out["naming"] = wr(named, "05_op_rows_naming_class_drugs.csv")
    ex = []
    for y in ys:
        p = T / f"op_{y}_contextual_examples.txt"
        if p.exists() and p.read_text().strip():
            ex.append(f"Year {y}\n" + p.read_text())
    (T / "05_op_contextual_examples_redacted.txt").write_text("\n\n".join(ex))
    # Spark NLP verdict (rule stated in the report): yes only if >=10% of rows non-blank AND median length >= 40 chars
    last = ctx.sort_values("year").iloc[-1]
    verdict = "YES" if (ctx.share_nonblank.mean() >= 0.10 and ctx.len_median.median() >= 40) else "NO"
    out["nlp"] = {"verdict": verdict, "share_nonblank_mean": float(ctx.share_nonblank.mean()), "median_len": float(ctx.len_median.median()),
                  "rows_nonblank_total": int(ctx.rows_nonblank.sum()), "rule": ">=10% of rows non-blank AND median non-blank length >=40 characters"}
    # figure: log-scale payment distribution
    fig, ax = plt.subplots(figsize=(7.4, 4))
    cmap = plt.get_cmap("Blues")
    for i, y in enumerate(ys):
        h = pd.read_csv(T / f"op_{y}_amount_hist_log10.csv")
        ax.plot(10 ** h.bin, h["count"], lw=1.6, color=cmap(0.35 + 0.65 * i / max(len(ys) - 1, 1)), label=str(y))
    ax.set_xscale("log")
    ax.set_yscale("log")
    style_ax(ax, "Open Payments: payment rows by amount (log-log)", "Payment amount, USD (log scale, bins of 0.25 in log10)", "Number of payment rows (log scale)")
    ax.legend(frameon=False, fontsize=8, ncol=3, labelcolor=INK2)
    out["fig"] = save(fig, "05_op_payment_distribution_log.png")
    return out


# ------------------------------------------------------------------ 6. manufacturer lookup
def manufacturers() -> dict:
    p = ROOT / "data/analysis/lookup_manufacturers"
    if not p.exists():
        return {}
    m = pd.read_parquet(p)
    wr(m.sort_values(["drug_class", "role", "evidence_rows"], ascending=[True, True, False]), "06_manufacturer_lookup.csv")
    both_class = m.groupby("maker_id").agg(maker_name=("maker_name", "first"), classes=("drug_class", lambda s: ", ".join(sorted(s))),
                                           roles=("role", lambda s: ", ".join(sorted(set(s))))).reset_index()
    amb = both_class[both_class.roles.str.contains(",") | both_class.roles.str.contains("both")]
    wr(amb, "06_manufacturer_ambiguity.csv")
    per_class = m.groupby(["drug_class", "role"]).maker_name.apply(lambda s: "; ".join(sorted(set(s)))).reset_index()
    wr(per_class, "06_manufacturers_by_class_role.csv")
    return {"lookup": m, "ambiguous": amb, "per_class": per_class}


# ------------------------------------------------------------------ 7. joins
def joins() -> dict:
    out = {}
    rows = []
    prod = read_analysis("product_year")
    asp = read_analysis("asp_quarterly")
    codes_by_year = {2022: set(asp[asp.quarter == "2022Q4"].hcpcs), 2023: set(asp[asp.quarter.str.startswith("2023")].hcpcs), 2024: set(asp[asp.quarter.str.startswith("2024")].hcpcs)}
    pb = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(str(ROOT / "raw/partb_api/partb_class_20*.parquet")))])
    pb = pb[pb.Rndrng_Prvdr_Ent_Cd == "I"]
    pb["spend"] = pb.Tot_Srvcs * pb.Avg_Mdcr_Alowd_Amt
    for y in range(2016, 2025):
        d = pb[pb.year == y]
        if y in codes_by_year:
            m = d.HCPCS_Cd.isin(codes_by_year[y])
            rows.append({"scope": "class-code rows", "year": y, "asp_files": "2022Q4 only (partial year)" if y == 2022 else "all four quarters",
                         "rows": len(d), "rows_matched": int(m.sum()), "share_rows": m.mean(), "share_units": d[m].Tot_Srvcs.sum() / d.Tot_Srvcs.sum(), "share_spend": d[m].spend.sum() / d.spend.sum()})
        else:
            rows.append({"scope": "class-code rows", "year": y, "asp_files": "none (ASP files start Oct 2022)", "rows": len(d)})
    for y in (2023, 2024):
        f = ROOT / f"raw/partb_api_alldrugs/drugs_ind_{y}.parquet"
        if f.exists():
            d = pd.read_parquet(f)
            d = d[~d.HCPCS_Cd.str.match("^9[01]")]
            d["spend"] = d.Tot_Srvcs * d.Avg_Mdcr_Alowd_Amt
            m = d.HCPCS_Cd.isin(codes_by_year[y])
            rows.append({"scope": "all individual drug rows (excl 90/91)", "year": y, "asp_files": "all four quarters", "rows": len(d), "rows_matched": int(m.sum()),
                         "share_rows": m.mean(), "share_units": d[m].Tot_Srvcs.sum() / d.Tot_Srvcs.sum(), "share_spend": d[m].spend.sum() / d.spend.sum()})
            u = d[~m].groupby("HCPCS_Cd").agg(units=("Tot_Srvcs", "sum"), spend=("spend", "sum")).sort_values("units", ascending=False).head(20).reset_index()
            wr(u, f"07_top20_unmatched_hcpcs_{y}.csv")
    out["asp_match"] = wr(pd.DataFrame(rows), "07_partb_to_asp_match_by_year.csv")
    # Part B class NPIs -> Open Payments (same payment year as service year)
    ys = _years_loaded()
    dcy = read_analysis("doctor_class_year")
    res, spec = [], []
    for y in ys:
        cp = ROOT / f"data/interim/op_class_{y}.parquet"
        if not cp.exists():
            continue
        paid = set(pd.read_parquet(cp, columns=["npi"]).npi.dropna())
        d = dcy[dcy.year.astype(int) == y]
        for c in ["ALL"] + CLASSES:
            g = d if c == "ALL" else d[d.drug_class == c]
            n = g.npi.nunique()
            hit = g[g.npi.isin(paid)].npi.nunique()
            res.append({"year": y, "drug_class": c, "class_npis": n, "with_payment_same_year": hit, "match_rate": hit / n if n else np.nan})
        dd = d.drop_duplicates("npi")
        t = dd.assign(matched=dd.npi.isin(paid)).groupby("specialty").agg(npis=("npi", "size"), unmatched=("matched", lambda s: (~s).sum())).reset_index()
        t["year"] = y
        t["unmatched_share_of_specialty"] = t.unmatched / t.npis
        t["share_of_all_unmatched"] = t.unmatched / t.unmatched.sum()
        spec.append(t.sort_values("npis", ascending=False).head(15))
    if res:
        out["npi_match"] = wr(pd.DataFrame(res), "07_partb_to_openpayments_match_by_year_class.csv")
        out["specialty"] = wr(pd.concat(spec), "07_unmatched_doctors_by_specialty.csv")
    return out


# ------------------------------------------------------------------ 8. outcome preview
def outcome_preview() -> dict:
    d = read_analysis("doctor_class_year")
    d["year"] = d.year.astype(int)
    out = {}
    cols = ["units_total", "biosimilar_share", "highest_priced_product_share", "spend_estimate",
            "payments_prior_year_from_originator_maker", "payments_prior_year_from_biosimilar_makers", "payments_prior_year_other"]
    rows = []
    for c in CLASSES:
        g = d[d.drug_class == c]
        for col in cols:
            s = g[col].dropna()
            if len(s):
                rows.append({"drug_class": c, "variable": col, "n_nonnull": len(s), "mean": s.mean(), "p10": s.quantile(.1), "median": s.median(), "p90": s.quantile(.9),
                             "share_zero": (s == 0).mean(), "share_one": (s == 1).mean() if "share" in col else np.nan})
    out["dist"] = wr(pd.DataFrame(rows), "08_outcome_distributions_by_class.csv")
    k = d.groupby(["npi", "drug_class"]).agg(pre=("n_pre2022_years", "first"), post=("n_post2022_years", "first")).reset_index()
    cnt = []
    for c in ["ALL"] + CLASSES:
        g = k if c == "ALL" else k[k.drug_class == c]
        cnt.append({"drug_class": c, "doctor_class_pairs": len(g), "pre_ge2": int((g.pre >= 2).sum()), "post_ge2": int((g.post >= 2).sum()),
                    "pre_ge2_and_post_ge2": int(((g.pre >= 2) & (g.post >= 2)).sum())})
    out["counts"] = wr(pd.DataFrame(cnt), "08_doctors_with_pre_and_post_years.csv")
    # top vs bottom quartile of prior-year originator-maker payments (within class-year), descriptive
    x = d.dropna(subset=["payments_prior_year_from_originator_maker"]).copy()
    if len(x):
        g = x.groupby(["drug_class", "year"]).payments_prior_year_from_originator_maker
        x["p25"] = g.transform(lambda s: s.quantile(.25))
        x["p75"] = g.transform(lambda s: s.quantile(.75))
        pay = x.payments_prior_year_from_originator_maker
        # "top" needs a positive payment: where most doctors got $0 the 75th percentile is 0 and everyone would be "top"
        x["grp"] = np.where((pay > 0) & (pay >= x.p75), "top", np.where(pay <= x.p25, "bottom", "middle"))
        tab = x[x.grp != "middle"].groupby(["year", "grp"]).agg(doctor_class_rows=("npi", "size"), mean_biosimilar_share=("biosimilar_share", "mean")).reset_index()
        out["quartile"] = wr(tab, "08_mean_biosimilar_share_top_vs_bottom_payment_quartile.csv")
        # same comparison inside each class (the pooled table mixes classes with very different biosimilar uptake)
        bc = (x[x.grp != "middle"].groupby(["drug_class", "year", "grp"]).agg(doctor_class_rows=("npi", "size"), mean_biosimilar_share=("biosimilar_share", "mean"))
              .reset_index().pivot(index=["drug_class", "year"], columns="grp", values=["doctor_class_rows", "mean_biosimilar_share"]))
        bc.columns = [f"{a}_{b}" for a, b in bc.columns]
        out["quartile_by_class"] = wr(bc.reset_index(), "08_biosimilar_share_top_vs_bottom_by_class_year.csv")
        fig, ax = plt.subplots(figsize=(7, 4))
        for gname, col in (("top", "#2a78d6"), ("bottom", "#eb6834")):
            t = tab[tab.grp == gname]
            ax.plot(t.year, t.mean_biosimilar_share, color=col, marker="o", lw=2, label=f"{gname}: prior-year payments from originator maker ({'above 75th pct, >$0' if gname=='top' else 'at or below 25th pct'})")
        ax.axvspan(2021.5, 2022.5, color=GRID, alpha=0.6)
        ax.text(2022, ax.get_ylim()[0] + 0.01, "2022\ntransition", fontsize=7, color=INK2, ha="center")
        style_ax(ax, "Biosimilar share, top vs bottom payment group (descriptive, classes pooled)", "Year", "Mean doctor biosimilar share")
        ax.set_xticks(sorted(tab.year.unique()))
        ax.legend(frameon=False, fontsize=8, labelcolor=INK2)
        out["fig"] = save(fig, "08_biosimilar_share_by_payment_quartile.png")
    return out


# ------------------------------------------------------------------ 9. scaling
def scaling() -> pd.DataFrame:
    rt = pd.read_csv(T / "op_runtime.csv")
    rt["gb"] = rt.bytes / 1e9
    rt["rows"] = rt.note.str.extract(r"rows=(\d+)").astype(float)
    return wr(rt, "09_runtime_log.csv")
