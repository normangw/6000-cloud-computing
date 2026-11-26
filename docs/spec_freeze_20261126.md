# Specification freeze, 2026-11-26

Frozen before any model is run. Nothing has been estimated; no exposure-outcome relationship has been looked at. Every result will be reported as an association, not a causal effect.
Sources: `docs/depose_plan.md` (final version after round 6; the numbered changes R1-S1 to R6-S3 and the reasons are in `docs/depose_log.md`), `docs/final_report.qmd` (PLANNED MODELS, Design choice box), owner decisions of 2026-11-22 and 2026-11-26.
Any change after this freeze requires a dated amendment entry in `docs/eda_log.md` before the changed analysis is run. **The statistics cheatsheet (`docs/stats_cheatsheet.md`) has not been supplied**: the test forms below are the standard textbook forms and will be revisited if the cheatsheet arrives.

Software planned (installed, measured 2026-11-22): Python with statsmodels 0.15.0 and scipy for all estimation and tests; no other package is needed.

## Samples and definitions common to all analyses

| Item | Frozen definition |
|---|---|
| Classes | Core: bevacizumab and rituximab (launch year L = 2020, first year with at least 11 doctors billing a biosimilar). Other classes descriptive only. |
| Doctors | Individual providers; physicians only (not nurse practitioners, physician assistants, clinical nurse specialists; optometry kept). |
| Specialty restriction (filter g) | Hematology-oncology and medical oncology only. Rituximab rheumatology: descriptive only. The "broad oncology group" (adds other oncology and hematology) is used only in descriptive feasibility tables. |
| At risk | Billed the originator in the year before launch (2019). 387 at risk and 220 events (bevacizumab); 982 at risk and 492 events (rituximab oncology). |
| Outcome Y | Doctor's biosimilar share of class billing units. Event = share of class units at least 50% (also reported at 25% and 75%, as the first observed biosimilar row, and as units at least 50% of baseline class units). |
| Exposure E | ln(1 + dollars paid in 2019 by the originator's maker, Purple Book family rule, main columns only); no payment row = $0. Robustness: 3-year average 2017-2019, any payment (0/1), yearly prior-year exposure. The unit of comparison for placebo reading is E divided by its standard deviation among payees in the class (2019). |
| Visible rows | A doctor-year with no visible class row (under 11 beneficiaries or not billing) is not in the risk set. |
| Standard errors | Clustered by doctor (NPI); state-clustered as a sensitivity. |

## What will be run (exactly)

1. **Discrete-time hazard (H3, main).** Logistic discrete-time hazard on person-year data, t >= 2020, per class; h = Lambda(beta E + year-since-launch indicators + specialty indicator + baseline-volume deciles + ln(1 + other manufacturers' payments) + ln(1 + biosimilar-side payments)); 17 parameters for bevacizumab oncology (events per parameter at least 10); cluster-robust SE by doctor; confirmatory interval 97.5% (Bonferroni level 0.025, m = 2). Support rule per class: (a) main-version 97.5% interval for beta below zero and (b) the two same-outcome sensitivities (censor at first gap; every gap at risk with no event) have same-sign point estimates inside the main interval; the fixed-denominator event is reported but outside the rule. H3 "supported" only if both classes are supported, "partly" if one; "not supported" is worded "no association distinguishable from zero at this sample size". Reported with hazard ratios and intervals, with the three event thresholds and the first-row event, the placebo A and B comparisons (R6-S3), the horse race, the empty-cell check (collapse deciles to quintiles if a cell is empty), and state effects / continuous volume / decile-by-time terms as robustness.
2. **Welch t-test by specialty (exploratory, supporting).** Standard two-sided Welch t-test (unequal variances, Welch-Satterthwaite degrees of freedom) of the doctor-level biosimilar unit share pooled over all visible post-launch years, top quartile among payees against no recorded payment (cut-offs from the 2019 baseline within class), separately for each class and specialty group (oncology; rheumatology; ophthalmology; other); a stratum is tested only with at least 100 doctors per exposure group. Reported with the Welch statistic, degrees of freedom, the mean difference with its 95% confidence interval and the two-sided p-value, unadjusted, labelled exploratory, with means, medians and the share with any biosimilar use beside it.
3. **Chi-square (exploratory, supporting).** Pearson chi-square test of independence of payment group (no recorded payment plus quartiles of non-zero 2019 payments) against adopter status (event at 50% by the end of 2022), per class; doctors with no visible row in 2020-2022 form a third status "not observed", reported by group, with extreme bounds (all not-observed as adopters, then as non-adopters); effect size: the risk difference, top quartile against none, with its 95% interval; test statistic, degrees of freedom and p-value reported, unadjusted, labelled exploratory.
4. **Post-launch gradient (H1, robustness).** Y = class-by-year + specialty-by-year + beta E + controls, t >= 2020, by OLS and by fractional logit (quasi-binomial logit), both with cluster-robust SE by doctor; five-year event study with primary window k = 0 to 2 (k = 3 and 4 flagged); baseline-fixed and yearly exposure; weighted by baseline units (main) and unweighted (robustness), called consistent only if the signs agree; the attrition check (does E predict still being visible?) with an inverse-probability-weighted sensitivity; two placebos on a common scale (R6-S3).
5. **Bonferroni.** Applied to the confirmatory family only: the H3 hazard coefficient in the two core classes (m = 2, level 0.025). All other tests (analyses 2 to 4 and every specialty stratum) are exploratory, reported unadjusted and labelled; a count of all specifications run is reported. (The earlier plan of adjusting across all classes and tests was narrowed by review round 1, R1-S8.)

Also frozen, but not run as analyses of the main claim: October 2022 add-on change, descriptive only (quarterly ASP ratios by quarter, annual class-level shares with the 2022Q4 boundary and 2019-2021 pre-trends, pegfilgrastim and AMP-based rows excluded, no break test, no ASP variable merged into a doctor-level outcome). The signs for H2 and H4 are labelled "expected direction, not tested".

## Not run

The product-level difference-in-differences (dropped), a regression discontinuity in time (rejected), any test across all six classes, any new main design.

## Known limits recorded at the freeze

U1 to U5 in `docs/depose_log.md` ("What this analysis cannot show"); R6-S3 and the Welch and chi-square forms have not been reviewed by the opposing expert beyond round 6.
