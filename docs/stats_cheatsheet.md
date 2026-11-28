# Statistics cheatsheet

The cheatsheet is `docs/stats_cheatsheet.html` ("t-test vs ANOVA vs MANOVA in R: Cheat Sheet"), supplied by the owner on 2026-11-28 and saved unchanged. Open it in a browser. This file only points to it and summarizes it; if the two disagree, the HTML wins.

Until 2026-11-28 this file was an empty placeholder, so the tests run on 2026-11-27 used standard textbook forms (owner decision of 2026-11-26). They were checked against the cheatsheet afterwards (amendment A8 in `docs/spec_freeze_20261126.md`, results in the report).

## When to use which test
Flowchart: number of outcomes (2+ means MANOVA) → number of groups → independent or paired/repeated. 2 independent groups: pooled t-test if variances are equal, Welch t-test (the R default) if not or unsure. 2 paired groups: paired t-test. 3+ independent groups: one-way ANOVA (`oneway.test` if variances are unequal) with Tukey. 3+ repeated: repeated-measures ANOVA. Fallbacks: Wilcoxon rank-sum, signed-rank or sign test, Kruskal-Wallis with Dunn (Holm), Friedman, permutation test. Relationships: Spearman or Kendall. Counts: chi-square, or Fisher's exact when expected counts are below 5.

## Assumption checks
Independence (a design question; clustered data need a mixed model). Normality of residuals or of each group: `shapiro.test` always paired with a Q-Q plot; with large n the central limit theorem is usually fine, otherwise use a rank or permutation test. Equal variances: `var.test`, `bartlett.test`, `car::leveneTest`; if violated, Welch. Outliers: boxplot, standardized residuals beyond |z| > 3. MANOVA only: multivariate normality, equal covariance matrices.

## Reporting format (estimate, CI, p-value, n, effect size)
Report the estimate and 95% confidence interval as well as p. Defaults: alpha = 0.05, two-sided. Strength word: p < 0.01 strong, 0.01-0.05 moderate, 0.05-0.10 weak, > 0.10 little or no evidence. Absence of evidence is not evidence of no difference. Templates for t-test, ANOVA, MANOVA and rank tests are in the HTML.

## Multiple comparisons
Many separate tests inflate the false-positive rate (6 tests at 5% give about 26% familywise). Test all groups at once (ANOVA), then adjusted pairwise follow-ups (Tukey; Holm for Dunn and pairwise Wilcoxon).

## Not covered by the cheatsheet
Regression models (logistic hazard, OLS, fractional logit), clustered standard errors and Bonferroni across a confirmatory family. For these the project follows `docs/spec_freeze_20261126.md`.
