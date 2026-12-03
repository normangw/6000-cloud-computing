# Graphic deck: sources and build notes (`slides_graphic.html`, `slides_graphic.pdf`)

Built 2026-12-03 beside the current deck. `index.html`, `slides.css`, `slides.pdf` and `SOURCES.md` are **not edited** and stay the fallback.
No new analysis, no number changed, no specification added: every value drawn comes from `outputs/tables/*.csv`, the report or `docs/scaling_notes.md`.
Palette: blue `#0073ae` and purple `#682c94` (plus the existing neutral greys for text and axes); PASS and FAIL always written out.
Colour key in the charts: bevacizumab blue, rituximab purple.

Animations run in the HTML only and advance on click; the arrow keys move forward and back. The PDF (`?print-pdf`) and `prefers-reduced-motion`
show the final state of every slide. Check script: `scripts/54_slides_graphic_check.js` (frame at every build step, overflow and source-line
overlap per step, one step back per slide, reduced-motion final state, no external request). Number check: `scripts/38_check_slide_numbers.py`
pointed at this file.

## Fixes applied to the text (checked first: none was in the current deck)

| Slide | Fix |
|---|---|
| 4 | "108 specifications" now reads: 108 in the frozen estimation; the report counts 137 in total (131 in "Full count of runs" + 6 in Stage 2). |
| 4 | Footnote marker "model<sup>1</sup>" (read as "model1") replaced by an asterisk. |
| 5 | Failed-check labels "H4", "H6", "H8" (audit check ids that clash with hypotheses H1-H4) replaced by the check names: linearity, calibration, link. |
| 5 | Doctors 253 and 646 reconciled with the at-risk counts 387 and 982 (`results_sample_check_20261127.csv`): 134 and 336 at-risk doctors have no visible row from 2020 (report, U4), so the models use 253 and 646. Footnote added. |
| 13 | Rewritten for the audience: three next steps, each marked "not run"; no internal to-do wording. |

## Graphics by slide (batch 1)

| Slide | Graphic | Values and source |
|---|---|---|
| 3 | Line charts of biosimilar share (2020-2024) and HHI (2019-2024), revealed year by year; slope chart of the brand allowed amount; payments in a separate panel | `results_05_class_share_by_year_20261127.csv`, `11_concentration_hhi_by_class_year_20261120.csv`, `12_allowed_per_unit_by_class_year_20261120.csv`, `11_originator_maker_payments_by_payment_year_20261120.csv` (physicians, share above 0) |
| 7 | PASS/FAIL tile grid (8 checks x 2 classes); rituximab link interval moving from logit to cloglog; quartile odds-ratio bars; largest calibration gap against the limit | `results_07_assumption_audit_checks_20261127.csv`, `results_06_hazard_linearity_20261127.csv` |
| 12 | Bar race at real run times (played 20 times faster) and speedup against the ideal line | `docs/scaling_notes.md` |

## Graphics by slide (batch 2)

| Slide | Graphic | Values and source |
|---|---|---|
| 6 | Forest plot kept as is (`img/forest_yearly_switching.png`); white masks uncover the rows top to bottom, placebos (purple) in place, any payment vs none last; dashed line at 1 redrawn over the masks | `results_01_hazard_coefficients_20261127.csv` via the unchanged figure |
| 8 | Coefficient plot, OLS then fractional logit, both classes, weighted and unweighted; bevacizumab unweighted sign disagreement (-0.000 vs 0.001) boxed; line vs S-curve drawing labelled "illustration, not data" with 23.8% | `results_07_assumption_audit_checks_20261127.csv` (G1, G2) |
| 9 | Boxplots kept as is (`img/box_share_by_payment_group.png`); masks uncover unpaid, then middle, then top; then the p-values (0.020 and 0.018, unadjusted) | `results_08_cheatsheet_checks_20261128.csv`, `results_09_cheatsheet_optional_20261128.csv` |
| 11 | Hidden-factor diagram: contracts and targeting point to payments and switching, measured association in blue, reverse arrow; labelled "judgment, not measured" | report U1-U5 text (no numbers) |

## Skipped and why

| Requested | Why skipped |
|---|---|
| Slide 7 calibration plot (observed vs predicted by risk decile) | The decile values are not in any output file (only the largest gap, 21.6 and 7.3, is stored). Shown instead: the largest gap against the limit of 10. |
| Slide 9 boxes redrawn as animated SVG | The box quartiles are not in any output file (the figure was drawn from a scratch extract), so the existing image is kept and uncovered group by group. |
| Slide 7 straight-line overlay on the quartile bars | The odds ratios a straight-line model implies at each quartile are not stored; computing them would be new analysis. The rule line at 1 is shown. |

## Known item flagged, not changed

- Slide 3 says "0 before launch" (report wording). `results_05_class_share_by_year_20261127.csv` has bevacizumab 2019 at 0.0049 (launch is counted from the first year with at least 11 doctors billing, 2020). The share lines therefore start in 2020; the wording is unchanged.
