# Graphic deck: sources and build notes (`slides_graphic.html`, `slides_graphic.pdf`)

Built 2026-12-03 beside the current deck. `index.html`, `slides.css`, `slides.pdf` and `SOURCES.md` are **not edited** and stay the fallback.
No new analysis, no number changed, no specification added: every value drawn comes from `outputs/tables/*.csv`, the report or `docs/scaling_notes.md`.
Palette: blue `#0073ae` and purple `#682c94` (plus the existing neutral greys for text and axes); PASS and FAIL always written out.
Colour key in the charts: bevacizumab blue, rituximab purple.

**Revision (2026-12-03, later): all animations removed and one slide added (16 slides).** Every slide now shows its final state
at once: no click builds, no masks over the PNG figures, no tweens (link interval, bar race), no slide transitions. Speaker notes no
longer mention clicks. New slide 7, "Where the odds ratios come from: a logistic regression": the yearly switching model as frozen
and run (`docs/spec_freeze_20261126.md` item 1 and A4), logit coefficients -0.024 and -0.139 with their odds ratios (report Results
and Assumption audit); slide 6 now labels those rows "logistic". Slides after 6 move down one (old 7-15 are now 8-16). The batch
tables below describe the click builds as first built; the graphics themselves are unchanged. Check script:
`scripts/54_slides_graphic_check.js` (overflow and source-line overlap per slide, no external request). Number check:
`scripts/38_check_slide_numbers.py` pointed at this file.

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

## Graphics by slide (batch 3) and the new slide order (15 slides)

Two slides were split to make room (no content dropped): the design slide became 4 (design) and 5 (frozen plan); the results slide became 6 (results) and 7 (the gradient-check equation). Slide numbers in the batch 1 and 2 tables above refer to the old 13-slide order.

| New | Old | Graphic | Values and source |
|---|---|---|---|
| 1 | 1 | Flow diagram: maker pays doctor, doctor picks originator or biosimilar, Medicare pays ASP + 6%; arrows one at a time | existing slide text |
| 2 | 2 | Four sources feed one panel in turn (row counts as on the slide); bars of payment-match coverage 2015-2024, 2020 in purple | report number table; `05_op_summary_by_year.csv`, `op_year_report_<year>_20261120.csv` |
| 3 | 3 | (batch 1) | |
| 4 | 4 | Timeline: 2019 exposure, then each year 2020-2024, then "switch = 50%"; switching clock = doctor-years not yet switched and switches per year | `results_06_hazard_categories_20261127.csv` (yr rows; totals 322/220 and 946/492) |
| 5 | 4 | Amendments as dated markers (2026-11-26 freeze, 11-27 A1-A7 and the 108-specification run, 11-28 A8-A11, 11-29 A10 Stage 2 and the 137 total), in date order | `docs/spec_freeze_20261126.md`; report run count |
| 6 | 5 | Switches-per-parameter bars (12.2, 27.3) grow, then the rule line at 10 | `results_06_hazard_events_per_param_20261127.csv` |
| 7 | 5 | Gradient-check equation moved to its own slide, unchanged | as before |
| 8-11 | 6-9 | (batches 1-2) | |
| 12 | 10 | Evidence ladder: confirmed (none), exploratory (all four estimated findings), not tested (H2, H4 add-on) | report statuses |
| 13-14 | 11-12 | (batches 1-2) | |
| 15 | 13 | Next steps as an ordered timeline, each marked "not run" | existing text |

The switching clock is drawn as outlined bars, not dots: one dot per doctor-year would need up to 413 dots per year, and grouping dots would round the counts.

## Skipped and why

| Requested | Why skipped |
|---|---|
| Slide 7 calibration plot (observed vs predicted by risk decile) | The decile values are not in any output file (only the largest gap, 21.6 and 7.3, is stored). Shown instead: the largest gap against the limit of 10. |
| Slide 9 boxes redrawn as animated SVG | The box quartiles are not in any output file (the figure was drawn from a scratch extract), so the existing image is kept and uncovered group by group. |
| Slide 7 straight-line overlay on the quartile bars | The odds ratios a straight-line model implies at each quartile are not stored; computing them would be new analysis. The rule line at 1 is shown. |

## Known item flagged, not changed

- Slide 3 says "0 before launch" (report wording). `results_05_class_share_by_year_20261127.csv` has bevacizumab 2019 at 0.0049 (launch is counted from the first year with at least 11 doctors billing, 2020). The share lines therefore start in 2020; the wording is unchanged.
