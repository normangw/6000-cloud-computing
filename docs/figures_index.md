# Figures index (150 dpi PNG, `outputs/figures/`)

Descriptive only: no tests or estimates. Source tables are in `outputs/tables/` and `data/analysis/`.

| file | what it shows | source table(s) | read with care |
|---|---|---|---|
| 02_partb_tot_benes_distribution.png | Share of Part B rows by number of beneficiaries (`Tot_Benes`), 2022-2024 full files; line marks the 11-beneficiary suppression threshold | `02_partb_tot_benes_hist_by_year.csv` | Rows with fewer than 11 beneficiaries are hidden by CMS, so small practices are under-represented. Only 2022-2024 profiles were rebuilt (2016-2021 would need new 3 GB downloads) |
| 03_biosimilar_share_by_class_year.png | Biosimilar units divided by all class units, per class and year, 2016-2024 | `03_class_year_summary.csv` | Unit-weighted, so a few high-volume doctors dominate (bevacizumab 2024: 0.72 unit-weighted vs 0.135 for the average doctor). Trastuzumab has only 41 doctors in 2024. Pegfilgrastim prices are low confidence |
| 04_asp_limits_by_class.png | ASP payment limit per billing unit by quarter, Oct 2022 to Oct 2024; colour = originator, grey = biosimilars | `04_asp_payment_limit_by_quarter.csv` | Pegfilgrastim limits are low confidence (originator falls $135 to $31). AMP-based rows are excluded from price analysis |
| 05_op_payment_distribution_log.png | Open Payments payment rows by amount (log-log), years 2019-2024 | `op_<year>_amount_hist_log10.csv` | Most rows are small (median about $17-20); a few large payments carry most of the dollars |
| 08_biosimilar_share_by_payment_quartile.png | Mean doctor biosimilar share for doctors in the top vs bottom group of prior-year payments from the originator side (Purple Book family rule), classes pooled, 2020-2024 | `08_mean_biosimilar_share_top_vs_bottom_payment_quartile.csv`; by class: `08_biosimilar_share_top_vs_bottom_by_class_year.csv` | Built from `doctor_class_year_20261118_pb` (run with `OPAN_DCY=doctor_class_year_20261118_pb`). Pooled across classes with very different uptake, so the gap mostly reflects class mix and changes sign over time. Inside classes the direction differs and some groups are tiny. "Top" requires a payment above $0. Not a test, not causal. 2020 uses 2019 payments |
| 10_within_class_unit_weighted_share_by_payment_group.png | Biosimilar units / class units for the top and bottom quartile of nonzero prior-year originator-side payments and for zero-payment doctors, one panel per class, 2020-2024 | `10_within_class_payment_comparison_20261118.csv` | From `doctor_class_year_20261118_pb`. Doctor shares weighted by doctor units. Hollow marker = fewer than 30 doctors (trastuzumab throughout). No tests. 2020 uses 2019 payments |
| 10_within_class_any_biosimilar_use_by_payment_group.png | Share of doctors with any biosimilar units, same groups and panels | same file | Same notes; "any use" is insensitive to volume |

## Fixed before publishing

- Figure 08 first version labelled every doctor "top" in class-years where the 75th percentile payment was $0 (filgrastim, 99.4% zero), which reversed the pattern. Fixed 2026-11-18; the old files are in `outputs/tables/_prev_20261118/`. Details in `docs/eda_log.md`.
- Figure 08 was rebuilt on 2026-11-18 from the Purple Book family-rule table; the version from the provisional Open Payments lookup is in `outputs/tables/_prev_20261118/pre_pb/`.
