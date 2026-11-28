# Slide deck: sources and build notes (final-results deck, 12 slides)

Replaces the 18-slide walk-through of commit 2765c72 (still in git history). Open `docs/slides/index.html` in a browser (offline: reveal.js 5.1.0 and KaTeX 0.16.11 in `vendor/`).
Arrow keys advance builds; `S` opens the speaker view with the notes (plain-language explanation of each term); `?print-pdf` is the print layout; `slides.pdf` is the 12-page export.
The deck matches `docs/final_report.qmd` (including the "Cheatsheet checks" sections of 2026-11-28) and changes no number. Associations only; the deck still says "not confirmed" and shows the assumption audit.

**2026-11-28 update (owner decisions).**
- Theme: blue `#0073ae` (main) and purple `#682c94` (accent) for every coloured element, figures included; no green or red; PASS and FAIL always written out. Neutral greys kept for body text and rules.
- Terms on the slides: "yearly switching model" (one footnote on slide 4: "discrete-time hazard model", equation (5), estimated as frozen with a specialty indicator per amendment A4), "switch" for event, "not yet switched" for at risk, "doctor-years" for person-years. File names and report headings in the source lines keep their real names. The report keeps "hazard".
- Slide 5: the model in plain form next to the small results table. It is the model that was estimated (`scripts/43_estimate_frozen_specs.R`, freeze item 1, A4): year, specialty indicator, baseline-volume deciles, other makers' and biosimilar makers' 2019 payments. The report's equation (5) is written with specialty-by-year effects; the estimated model has a specialty indicator only (as frozen).
- Slide 6 (new, id `s5b`): forest plot of the existing estimates (`results_01_hazard_coefficients_20261127.csv`, 97.5% intervals as stored); no new model.
- Slide 8 (cheatsheet checks): the three-group row is replaced by boxplots of post-launch biosimilar share by 2019 payment group for rituximab oncology, bevacizumab oncology (not tested: fewer than 100 top-paid doctors, shown for completeness) and bevacizumab eye doctors (the stratum that was tested), same axes, doctors as faint anonymous dots; the three-group p-values moved to the caption.
- Figures: `scripts/48_slide_figures.R` (R 4.3.3, base graphics), from the anonymous scratch extract and the results CSV; files `img/box_share_by_payment_group.png`, `img/forest_yearly_switching.png`. `img/03_biosimilar_share_by_class_year.png` is not used by the deck.

Checks run (2026-11-28): `scripts/38_check_slide_numbers.py` 0 unmatched numeric tokens on 12 slides; `scripts/37_slides_check.js` 12 slides, no external request, no page error, notes on every slide. Its only overflow flag is on slide 5 and concerns KaTeX's hidden accessibility MathML copy of the equation (clipped, never displayed); the visible equation fits its box (screenshot checked).

| Slide | Numbers | Source in the report (or other file) |
|---|---|---|
| 1 Question | 6% add-on; six classes | Summary, Hypotheses; `configs/classes.yaml` |
| 2 Data and joins | 99,948; 13,292; 117,174,368; 16,363; 2,256; 79.5% to 89.1%; 100%; 0.08%; 11 | Data processing diagram and its number table; Summary |
| 3 Descriptive | 2024 shares 0.94, 0.89, 0.73, 0.72, 0.44, 0.065; 0.734 to 0.575; five of six; 0.86 to 0.49; 85.9%, 0.000, 0.979 | Summary; "What the new years show (descriptive)" |
| 4 Design and freeze | 2026-11-26; 108; A1-A7 (2026-11-27); A8-A9 (2026-11-28); 30% and 70%; 18 parameters; 50% | Results (specifications paragraph); `docs/spec_freeze_20261126.md` |
| 5 Results | 0.870 (0.767 to 0.987); 0.976 (0.840 to 1.134); -0.0154 (-0.0277 to -0.0031); 0.0000 (-0.0122 to 0.0122); 253 / 322 / 220; 646 / 946 / 492; 12.2; 27.3; 2.7; 13% | Summary of results and their status; hazard regressions table; unit paragraph |
| 6 Forest plot | figure only (odds ratios and 97.5% intervals) | `outputs/tables/results_01_hazard_coefficients_20261127.csv`; Appendix "1. Discrete-time hazard" |
| 7 Assumption audit | 12.2 and 27.3; 2.33; 21.6; -0.163 to 0.014; rule thresholds 10, 5 | Assumption audit tables |
| 8 Cheatsheet checks | 0.750; 0 of 143, 8 of 1,392, 1.000; 0.245, 0.630; 0.020, 0.018; 0.588 vs 0.682; 0.190; more than 100 | "Cheatsheet checks (amendment A8 ...)" and "Optional cheatsheet tests (amendment A9 ...)"; `results_08_cheatsheet_checks_20261128.csv`, `results_09_cheatsheet_optional_20261128.csv` |
| 9 Headline | 0.870 | Assumption audit, "What the results can support" |
| 10 Cannot show | none | "What this analysis cannot show" (U1-U5); Assumptions that cannot be tested |
| 11 Spark | 159.0, 150.3, 83.7, 64.0 s; 1.79; 2.35; 9 runs; 117,174,368 | `docs/scaling_notes.md`; `docs/spark_cluster_onepage.qmd` |
| 12 Next steps | none | `docs/depose_log.md` (questions for the owner); Cheatsheet checks; Assumption audit |

Wording rule used on the slides: "associated with", "not confirmed", "exploratory", "no association distinguishable from zero at this sample size"; no causal wording.
