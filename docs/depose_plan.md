# Plan under review (final version after round 6)

Written 2026-11-26 for the adversarial review. Nothing here has been estimated; no model has been run. Every result is an association, not a causal effect.
Items marked **(unrecorded)** are not in the repository wording of the report; they are filled in here so the plan is concrete and are to be confirmed by the owner.
Changes since round 0 are marked `[R<round>-S<n>]` and listed under "Revision history".

## Context in one paragraph

Question: are doctors' choices between an originator biologic and its biosimilars in Medicare Part B associated with (a) prior-year payments from the
originator's manufacturer to the doctor (Open Payments) and (b) the ASP add-on (6%, or 8% of the originator's ASP for qualifying biosimilars from Oct 1, 2022)?
Core classes: bevacizumab and rituximab (both launch in 2020 by the definition "first year with at least 11 doctors billing a biosimilar"); other classes are descriptive.
Outcome Y = doctor's biosimilar share of class billing units. Exposure E = ln(1 + dollars paid in the year before launch by the originator's maker, matched through the Purple Book
at manufacturer level; no payment row = $0). Part B hides rows under 11 beneficiaries and excludes hospital-billed claims; Open Payments 2020 has a COVID-shaped dip; NPI match to
Open Payments is 79.5% to 89.1% of class doctors by year; nurse practitioners, physician assistants and clinical nurse specialists enter Open Payments only from program year 2021.

## The six analyses

1. **Main (H3): discrete-time hazard of biosimilar adoption.** Event: first year t >= L_c (2020) in which the doctor's biosimilar share reaches 50% of class units. At risk: physicians
   (individual providers) in hematology-oncology and medical oncology who billed the originator in L_c - 1; never-adopters censored at 2024. Logistic link, h_ict = Lambda(beta E_ic +
   lambda_ct + mu_s(i),t + X_ic'gamma), class-by-year and specialty-by-year controls, other controls (baseline units, other manufacturers' payments, state), standard errors clustered by
   doctor (NPI). Expected sign beta < 0. Rituximab rheumatology is descriptive only. Counted (not modelled): 220 events (bevacizumab oncology, 387 at risk) and 492 events (rituximab
   oncology, 982 at risk) against a pre-committed threshold of 200.
   - `[R1-S1]` **Visible rows only.** A doctor-year with no visible class row (suppressed under 11 beneficiaries, or not billing) is not in the risk set for that year (the event cannot be
     observed); the doctor returns to the risk set when a row is visible again. Sensitivity: censor the doctor at the first non-visible year after launch.
   - `[R2-S1]` **Which version is main, and the disagreement rule.** The visible-rows version is main. Three sensitivities are reported with it: (i) censor at the first non-visible year; (ii) count every
     non-visible year as at risk with no event; (iii) a fixed-denominator event: biosimilar units in year t at least 50% of the doctor's baseline (L_c - 1) class units, which cannot jump because the
     denominator shrinks. `[R3-S1]` (replaces the sign-only rule) Rule fixed now: H3 is called supported only if (a) the main version's 97.5% interval for beta lies below zero (`[R4-S1]` 97.5% matches the Bonferroni level 0.025 for m = 2; every other interval in the report is 95% and labelled exploratory), and (b) versions (i) and (ii), which use the same
     outcome with different handling of non-visible years, have point estimates of the same sign that fall inside the main version's interval. Version (iii) measures a different outcome (units against a
     fixed baseline), so it is reported and described but is not part of the rule. Magnitudes are reported as hazard ratios with intervals; no minimum size is recorded, so a near-null association will be
     labelled "not supported", which is the intended conservative reading. Otherwise the report says "not supported" or "not robust to the handling of non-visible years", whatever the main coefficient is. `[R4-S1]` The verdict is per class (bevacizumab oncology, rituximab oncology): H3 is "supported" only if
     both classes are supported, "partly supported" if one is, and the classes are not pooled. "Not supported" is worded as "no association distinguishable from zero at this sample size" with the interval shown, never as evidence of no association; where the interval is wide the report says the data
     cannot tell a small association from none.
   - `[R1-S2]` (revised by R2-S7) **Volume.** Baseline volume enters as baseline-volume decile indicators (the confirmed design). The continuous ln(baseline class units) term and deciles-by-years-since-launch
     interactions are robustness runs, never entered together with the deciles in the main model. Sensitivity: the half of at-risk doctors with the higher baseline volume, run only with a model small
     enough for the events-per-parameter rule in R2-S7 (otherwise reported as infeasible).
   - `[R2-S7]` **Parameter budget.** At least 10 events per estimated parameter. Main model for bevacizumab oncology (220 events, so at most 22 parameters): years-since-launch indicators (4), specialty
     indicator (1), baseline-volume deciles (9), exposure (1), other manufacturers' payments and biosimilar-side payments (2) = 17. State effects are not in the main model (state-clustered standard errors and
     state indicators are sensitivities). Separation check: report the cells (decile by specialty by year since launch) with no events; if any cell is empty, collapse deciles to quintiles before fitting.
   - `[R1-S3]` **Threshold and event definition.** The event is reported at 50% (main), 25%, 75%, and as first observed biosimilar row. All four are reported; none is chosen after seeing results.
   - `[R1-S6]` **Exposure.** Main E uses 2019 payments (L_c - 1, before the 2020 dip); no payment year after 2019 is used as exposure in the hazard. Pre-specified robustness exposure: the 3-year average
     of 2017-2019 payments. The yearly prior-year exposure appears only as a labelled robustness run.
   - `[R1-S7]` **Placebo and horse race (required report items).** `[R3-S3]` Two placebos are reported next to the main coefficient: (A) 2019 payments from makers with no product in any class (small, unrelated payers);
     (B) 2019 payments from the large payers (`[R4-S3]` top 15 by total Open Payments dollars over 2015-2019 only, so no post-baseline information is used) that are not an originator-side or biosimilar-side maker in any of the six classes (large, unrelated payers; excludes Genentech, Pfizer-family,
     Amgen and Janssen). Payments in 2019 from makers with no product in any class are reported next to the main coefficient; so is the control for all other
     manufacturers' payments and for biosimilar-side payments. The within-doctor design is the check for practice-level relationships shared across classes. `[R4-S2]` The main model already conditions on ln(1 + payments from all other manufacturers), so the main coefficient is the originator
     maker's payments beyond other makers' payments; the report also shows the rank correlation between E and those other payments (a covariate-to-covariate correlation, no outcome involved).
2. **Welch t-test, top against no-payment exposure groups, by specialty (unrecorded details).** `[R1-S4]` Outcome fixed as the doctor's biosimilar unit share pooled over all visible
   post-launch years (units summed, no year chosen); strata: class by specialty group (`[R2-S2]` groups defined: oncology = hematology-oncology plus medical oncology; rheumatology; ophthalmology; other; a stratum is tested only if each exposure group has at least 100
   doctors, otherwise it is reported descriptively); groups: top quartile among payees against no recorded payment, quartile cut-offs taken from the 2019 baseline within class; reported as the mean difference with its interval; labelled exploratory and supporting; the choice of test and the reporting format wait for `docs/stats_cheatsheet.md` (still a placeholder), `[R6-S1]` (owner decision 2026-11-26, supersedes the descriptive-only wording) analysis 2 is the standard two-sided Welch t-test (unequal variances, Welch-Satterthwaite degrees of freedom) with the 95% confidence interval of the difference in means and the p-value, reported as exploratory and supporting (unadjusted; see R1-S8); group means, medians and the share with any biosimilar use are reported beside it; the statistics cheatsheet has not yet been supplied; doctors in the same practice or state are not independent and practice identifiers are not in the data.
3. **Chi-square test of independence (unrecorded details).** `[R1-S5]` Adopter status fixed as "event (50%) by the end of 2022" (three outcome years from launch); payment group as in analysis 2 plus
   an ordering view; reported as the risk difference with its interval; exploratory and supporting. `[R2-S3]` Doctors with no visible row in 2020-2022 are NOT dropped: they form a third status, "not observed",
   reported by payment group next to adopters and non-adopters; the test uses observed doctors only, and an extreme-bounds table counts all not-observed doctors first as adopters and then as non-adopters.
4. **Post-launch gradient (H1, robustness).** Y_ict = lambda_ct + mu_s(i),t + beta E_ic + X'gamma + eps, t >= L_c, estimated by OLS and by a fractional logit (shares in [0, 1]); a
   five-year event-study version; standard errors clustered by doctor; exposure as in `[R1-S6]`. `[R2-S4]` The event study's primary window is k = 0 to 2 (2020-2022); k = 3 and 4 are reported but flagged because
   the baseline exposure is then 4 to 5 years old; both the baseline-fixed exposure and the yearly prior-year exposure are reported. Estimates are weighted by baseline units (main) and unweighted (robustness). `[R3-S2]` The gradient is called consistent only if the weighted and unweighted estimates have the same sign; otherwise it is
   reported as "depends on weighting" (weighted speaks about volume, unweighted about the typical doctor). The attrition check (does E predict still being visible in year t?) is promoted from an extra check to a required report item
   beside the gradient, with an inverse-probability-weighted version as a sensitivity. Placebo reading rule, fixed now (`[R5-S1]`, revised by `[R6-S3]`; R6-S3 was written after the last review round and has not been attacked): the main exposure and each placebo are put on a common scale before comparison: each is ln(1 + dollars) divided by its standard deviation among payees in the class (the SD is taken from the 2019 baseline year), so coefficients are per one SD among payees; an extensive-margin version (any payment, 0/1) is reported for all three exposures as well. Each placebo is estimated in the same model as the main exposure, and the report shows the difference between the main coefficient and each placebo coefficient with its 97.5% interval, for placebo A and for placebo B separately. If an interval includes zero, the report says the data cannot tell the originator maker's payments from general payment-proneness for that placebo; the originator-maker association is called "more negative than the placebo's" only if the whole interval lies below zero for BOTH placebos; if only one does, it is called "partly". A null placebo is not read as clearing the main coefficient.
5. **Bonferroni adjustment.** `[R1-S8]` The confirmatory family is the H3 hazard coefficient in the two core classes (m = 2, adjusted level 0.025 if a level is used). Analyses 2 to 4 and all
   specialty strata are exploratory: reported without adjustment and labelled as such. `[R2-S5]` Exploratory results appear in a table headed "exploratory", without expected-sign wording; the 25%, 75% and
   first-row events and the other variants are listed as "sensitivities of the primary test" with a count of all specifications run.
6. **October 2022 add-on change (H2, H4): descriptive only.** ASP ratio trajectories (biosimilar limit over originator limit, 2019Q1-2024Q4), margin arithmetic, and a class-level event-study picture;
   no inference. `[R2-S6]` Quarterly ASP ratios are plotted by quarter (no annual alignment); annual Part B class-level shares are plotted by year with the 2022Q4 boundary marked; no ASP variable is merged into a doctor-level
   outcome. The hypothesis wording for H2 and H4 is the owner-approved text; `[R6-S2]` the stated positive signs for H2 and H4 are labelled "expected direction, not tested" wherever they appear (owner decision 2026-11-26). `[R1-S9]` The picture shows 2019-2021 pre-trends; 2022 is a mixed year shown separately; pegfilgrastim and AMP-based rows are excluded; no break test; the status column says the picture
   cannot separate the policy from trend. The product-level difference-in-differences was dropped (2 non-qualifying products in 1 class against a threshold of 5 in 2 or more classes; no overlap on price at 2022Q3).

## Other planned checks already in the report (not estimated)

Within-doctor, across-manufacturer design (541 doctors with variation in exposure and outcome; 246 for comparable-maturity class pairs); leads and placebo checks; omitted-variable sensitivity;
reverse-direction check; attrition model; cluster-by-state sensitivity.

## Revision history

- Round 0 (2026-11-26): the plan as stated by the owner and as written in `docs/final_report.qmd`.
- Round 1 (2026-11-26), reasons in `docs/depose_log.md`:
  - R1-S1 visible-rows-only risk set (attack 1: the 11-beneficiary floor); R1-S2 volume controls and half-sample sensitivity (attack 1); R1-S3 thresholds 25/50/75% and first row (attack 1: arbitrary threshold);
  - R1-S4 fixed outcome, strata and groups for the t-test (attack 2); R1-S5 fixed adopter window for the chi-square (attack 3); R1-S6 baseline 2019 exposure and 3-year average (attack 4, and the 2020 dip);
  - R1-S7 placebo exposure and horse race as required report items (attack 4); R1-S8 confirmatory family defined (attack 5); R1-S9 descriptive-only picture with pre-trends and a trend caveat (attack 6).
- Round 2 (2026-11-26), reasons in `docs/depose_log.md`:
  - R2-S1 main version of the risk set and the sign-agreement rule, plus the fixed-denominator event (attack 1); R2-S2 specialty groups and minimum cell size for the t-test (attack 2);
  - R2-S3 "not observed" status and extreme bounds instead of dropping doctors (attack 3); R2-S4 event-study window, both exposures, placebo reading rule (attack 4);
  - R2-S5 exploratory labelling (attack 5); R2-S6 ASP alignment and the open H4 sign question (attack 6); R2-S7 parameter budget and separation check; deciles main, continuous volume term to robustness (cross-cutting).
- Round 3 (2026-11-26), reasons in `docs/depose_log.md`:
  - R3-S1 interval-based support rule instead of sign-only (attack 1); R3-S2 weighting disagreement rule and required attrition check (attack 4); R3-S3 second placebo from large unrelated payers (cross-cutting).
- Round 4 (2026-11-26), reasons in `docs/depose_log.md`:
  - R4-S1 interval level 97.5% to match the Bonferroni level, per-class verdicts and the wording of "not supported" (attack 1); R4-S2 placebo size rule and the horse-race point (attack 4); R4-S3 placebo payer list from 2015-2019 totals only (cross-cutting).
- Round 5 (2026-11-26): the expert found nothing new of severity 3 or more. One residual point (the placebo containment rule is too loose with a wide interval) was fixed by R5-S1 after the round; R5-S1 has not been reviewed.
- Round 6 (2026-11-26), restricted to R5-S1 (reasons in `docs/depose_log.md`): R6-S3 common scale for the placebo comparison and an A-and-B agreement rule (revises R5-S1). Owner decisions of the same day: R6-S1 standard Welch t-test with a 95% interval and p-value; R6-S2 labelling of the H2 and H4 signs.
