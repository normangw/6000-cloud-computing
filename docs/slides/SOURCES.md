# Slide deck: sources and build notes (final-results deck, 10 slides)

Replaces the 18-slide walk-through of commit 2765c72 (still in git history). Open `docs/slides/index.html` in a browser (offline: reveal.js 5.1.0 and KaTeX 0.16.11 in `vendor/`).
Arrow keys advance builds; `S` opens the speaker view with the notes (plain-language explanation of each term); `?print-pdf` is the print layout; `slides.pdf` is the 10-page export.
The deck matches `docs/final_report.qmd` at commit f68ad51 and changes no number. Associations only; no analysis is confirmatory after the assumption audit.

Checks run: `scripts/37_slides_check.js` (10 slides, no overflow, no external request, no page error, notes present) and `scripts/38_check_slide_numbers.py` (0 unmatched numeric tokens against the report, scaling notes, Spark one-pager, eda log, CLAUDE.md and output tables). A separate check against `docs/final_report.qmd` alone found every numeric token on slides 1-8 and 10; the only tokens not in the report are the Spark timings on slide 9 (159.0, 150.3, 83.7, 64.0 s; 1.79, 2.35), which come from `docs/scaling_notes.md` and `docs/spark_cluster_onepage.qmd`. Spelled-out numbers in the speaker notes were checked by hand.

| Slide | Numbers | Source in the report (or other file) |
|---|---|---|
| 1 Question | 6% add-on; six classes | Summary, Hypotheses; `configs/classes.yaml` |
| 2 Data and joins | 99,948; 13,292; 117,174,368; 16,363; 2,256; 79.5% to 89.1%; 100%; 0.08%; 11 | Data processing diagram and its number table; Summary |
| 3 Descriptive | 2024 shares 0.94, 0.89, 0.73, 0.72, 0.44, 0.065; 0.734 to 0.575; five of six; 0.86 to 0.49; 85.9%, 0.000, 0.979 | Summary; "What the new years show (descriptive)" |
| 4 Design and freeze | 2026-11-26; 108; A1-A7 (2026-11-27); 30% and 70%; 18 parameters | Results (specifications paragraph); `docs/spec_freeze_20261126.md` |
| 5 Results | 0.870 (0.767 to 0.987); 0.976 (0.840 to 1.134); -0.0154 (-0.0277 to -0.0031); 0.0000 (-0.0122 to 0.0122); 2.7-fold; 13% | Summary of results and their status; unit paragraph |
| 6 Assumption audit | 12.2 and 27.3; 2.33; 21.6; -0.163 to 0.014; rule thresholds 10, 5 | Assumption audit tables |
| 7 Headline | 0.870 | Assumption audit, "What the results can support" |
| 8 Cannot show | none | "What this analysis cannot show" (U1-U5); Assumptions that cannot be tested |
| 9 Spark | 159.0, 150.3, 83.7, 64.0 s; 1.79; 2.35; 9 runs; 117,174,368 | `docs/scaling_notes.md`; `docs/spark_cluster_onepage.qmd` |
| 10 Next steps | none | `docs/depose_log.md` (questions for the owner); Assumption audit |

Wording rule used on the slides: "associated with", "not confirmed", "exploratory", "no association distinguishable from zero at this sample size"; no causal wording (checked by a word scan of slides and notes).
