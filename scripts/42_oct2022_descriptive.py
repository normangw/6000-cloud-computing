"""Descriptive tables for the Oct 2022 add-on change (H4 / H2). No estimate of any effect: price ratios by quarter and class-level shares by year.
Frozen rules (docs/spec_freeze_20261126.md): AMP-based rows excluded; pegfilgrastim excluded from the ratio table; no break test; no ASP variable merged into doctor outcomes.
Writes outputs/tables/results_05_asp_ratio_by_quarter_20261127.csv and results_05_class_share_by_year_20261127.csv (aggregates only)."""
import pandas as pd, pyarrow.dataset as ds
rd = lambda p: ds.dataset(p, format="parquet", partitioning="hive").to_table().to_pandas()
a = rd("data/analysis/asp_quarterly_20261120_pb_2019_2024"); a = a[a.drug_class.notna() & ~a.flag_amp_based.fillna(False) & (a.drug_class != "pegfilgrastim")]
rows = []
for (c, q), g in a.groupby(["drug_class", "quarter"]):
    o = g[g.product_type == "originator"]; b = g[g.product_type == "biosimilar"]
    if o.empty or b.empty: continue
    ol = o.payment_limit.iloc[0]; r = b.payment_limit / ol
    rows.append(dict(drug_class=c, quarter=q, originator_limit=round(ol, 3), n_biosimilar_codes=len(b), n_with_8pct_flag=int(b.flag_8pct.fillna(False).sum()), ratio_min=r.min(), ratio_median=r.median(), ratio_max=r.max(),
                     addon_6pct_per_unit=ol * 6 / 106, class_intensity_extra_2pct_per_unit=0.02 * ol / 1.06))
t = pd.DataFrame(rows).round(4); t.to_csv("outputs/tables/results_05_asp_ratio_by_quarter_20261127.csv", index=False)
c = rd("data/analysis/class_year")[["drug_class", "year", "doctors", "units_originator", "units_biosimilar", "units_total", "biosimilar_share"]]; c["year"] = c.year.astype(int); c = c.sort_values(["drug_class", "year"])
c["share_change_vs_prior_year"] = c.groupby("drug_class").biosimilar_share.diff(); c["note"] = c.drug_class.map(lambda x: "pegfilgrastim: low-confidence prices, excluded from the Oct 2022 analysis" if x == "pegfilgrastim" else "")
c[(c.year >= 2019)].round(4).to_csv("outputs/tables/results_05_class_share_by_year_20261127.csv", index=False)
print(t[t.quarter.isin(["2022Q3", "2022Q4", "2023Q4"])].to_string(index=False)); print(c[c.year >= 2019].pivot(index="year", columns="drug_class", values="biosimilar_share").round(3).to_string())
