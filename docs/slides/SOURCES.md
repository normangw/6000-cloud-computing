# Slide deck: sources, assumptions and build notes

Open `docs/slides/index.html` in a browser (works offline: reveal.js 5.1.0 and KaTeX 0.16.11 are copied into `vendor/`, MIT licences included).
Arrow keys advance builds and slides; `S` opens the speaker view with the notes; `?print-pdf` is the print layout. `slides.pdf` is the 18-page export.

Nothing in this project has been estimated, so the deck shows no coefficients, p-values, effects or fitted results. Every dollar figure on slide 4 is
hypothetical and labelled so. Illustrations that are not data (slide 15 line shapes, slide 16 doctor rows) are labelled hypothetical.

## Numbers by slide

All files are in the repository. "Report" = `docs/final_report.qmd`. The script `scripts/38_check_slide_numbers.py` checks that every numeric token on
the slides and in the speaker notes appears as a whole number in the report, `docs/scaling_notes.md`, `docs/spark_cluster_onepage.qmd`, `docs/eda_log.md`,
`CLAUDE.md`, `outputs/tables/*.csv` or the class-code lookup (result: 0 unmatched tokens). Spelled-out numbers in the notes were checked by hand.

| Slide | Numbers and facts | Source |
|---|---|---|
| 1 Title | none | |
| 2 Key terms | 6% / 8% add-on, J9035 | Report (Economic framework, assumption iii); `data/analysis/lookup_class_codes` |
| 3 Classes | codes J9035, Q5107, Q5118, Q5126, Q5129; brands and makers; 2024 biosimilar unit shares 0.065, 0.73, 0.72, 0.44, 0.94, 0.89; 41 doctors (trastuzumab 2024) | `data/analysis/lookup_class_codes`, `lookup_manufacturers_20261120_pb`; Report summary and "Biosimilar uptake differs by class"; `outputs/tables/03_class_year_summary.csv`. **"What each treats" is a general description, not from the report.** |
| 4 Industry | hypothetical $1,000 / $700 ASP; $60, $80; $1,060, $760, $780; 6% and 8%; five years | Report, "How the industry pays for these drugs" and Economic framework assumption (iii) (CMS Biosimilar FAQ, checked 2026-11-22, owner-supplied) |
| 5 Data sources | 99,948 class-code rows; 13,292 doctors; 2013–2024; 117,174,368 rows; 2015–2024; 16,363 ASP rows; 24 quarters 2019Q1–2024Q4; 2,256 Purple Book rows; match rates 100% (2019–2024) and 79.5% to 89.1%; "counts under 11 hidden" | Report (data diagram, Data, skeptic table); `outputs/tables/01_data_inventory.csv`, `05_op_summary_by_year.csv`, `qa_report_asp2022q_20261120.md` |
| 6 Pipeline | 97,666 rows; 13,292 doctors; 22 checks pass, 0 fail; 30 tests pass | Report (data diagram); `outputs/qa_report_20261120_pb.md` |
| 7 Spark scaling | medians 159.0, 150.3, 83.7, 64.0 s; speedups 1.79 and 2.35; 1.95 (read); 10 s start-up; 7,205,845 rows; 1,740,759 doctors; 0 differing cells | `docs/scaling_notes.md`; `docs/spark_cluster_onepage.qmd`; `outputs/tables/spark_stage_times_*.csv`, `spark_compare_*.csv` |
| 8 Assumptions 1 | dates 2026-11-20 and 2026-11-22; program year 2021; 25 events; 0.000; 11 doctors; 2016–2019; 2, 2, 0 years; 41 doctors | Report (Sample sections, Specialty findings, Design choice box, Changes from the proposal); log entries of 2026-11-20 and 2026-11-22 |
| 9 Assumptions 2 | 0.08%; $0; 6/106; five years; years 2013–2024, 2015–2024, 2019Q1–2024Q4, 2016–2024; April at 22% | Report (Economic framework, Data, symbol table); CLAUDE.md; log 2026-11-18 and 2026-11-20 |
| 10 Funnel | bevacizumab 4,886 → 4,853 → 643 → 387 → 220; rituximab 3,297 → 3,205 → 1,109 → 982 → 492; rheumatology 554 → 367 → 25; both strata 1,349 and 517 | `outputs/tables/sample_filters_20261120.csv` (4,886; 4,853; 3,297; 3,205), `sample_filters_efg_20261120.csv` (643; 1,109; 554), `feasibility_B_20261120.csv` (387; 220; 982; 492; 367; 25; 1,349; 517) |
| 11 Framework | 0.2, 0.06, 0.08 in the equations | Report, "Stylized profit function (STYLIZED, NOT ESTIMATED)" |
| 12 Data so far | shares 0.94, 0.89, 0.73, 0.72, 0.44, 0.065; 0.734 to 0.575; 85.9%, 0.000, 0.979, 0.080, 0.834 | Report summary and Specialty findings; figure `outputs/figures/03_biosimilar_share_by_class_year.png` (from `03_class_year_summary.csv`) |
| 13 Hypotheses | H1–H4 wording, outcome, expected sign, status | Report, Hypotheses table (owner-approved wording, 2026-11-22) |
| 14 Timeline | launch years 2016, 2018 (two classes), 2020 (three classes); data years; 11 doctors; the Oct 1, 2022 add-on change | Report (Exposure window); CLAUDE.md; log 2026-11-20 |
| 15 DiD fails | 0.197 and 0.226 (rank correlations); 0.734 to 0.575; 2 products in 1 class vs threshold 5 in 2+ classes; 0.268–0.931 and 0.989–1.435; about nine time points | Report (Concerns table, diagnostics a, opposing-expert feasibility E, RD in time) |
| 16 Hazard | 220 and 492 (517 both strata) vs threshold 200; 10% margin; 50% event | Report (equation 5, Design choice box, feasibility B); `feasibility_B_20261120.csv` |
| 17 Robustness and limits | 541 vs 500; 246 (below half of 500) | Report (feasibility A, within-doctor design); `feasibility_A_20261120.csv` |
| 18 Next steps | milestone dates Dec 3, Dec 6, Dec 10 (marked "not verified against the course page") | CLAUDE.md, "Milestones" |

## Assumptions and choices shown, with decision dates

| Choice | Decision date | Source |
|---|---|---|
| Physicians only; NP, PA and clinical nurse specialists separately; optometry kept | 2026-11-20 | Report; log 2026-11-20 (CMS sources supplied by the owner) |
| Individual providers only in Part B | **date not recorded** | CLAUDE.md filters; the reason is not recorded in the report |
| Core classes bevacizumab and rituximab | 2026-11-20 | Report; log 2026-11-20 |
| Oncology only for the main hazard; rituximab rheumatology descriptive only | 2026-11-22 | Report Design choice box; log 2026-11-22 (owner confirmation) |
| At risk = billed the originator in the year before launch | 2026-11-22 | Report equation (5) text; log |
| Hazard event = biosimilar share reaches 50% of class units | 2026-11-22 | Owner confirmation, log |
| Launch year = first year with at least 11 doctors billing | first recorded in the log 2026-11-20; **decision date not recorded** | CLAUDE.md; report |
| Exposure = ln(1 + dollars) from the originator's maker, year before launch | equation written 2026-11-22 | Report equations and symbol table |
| No payment row coded $0 ("no recorded payment") | 2026-11-20 (code inspection) | Log 2026-11-20 |
| Purple Book roles time-invariant; commercial partners in sensitivity runs only | 2026-11-18 | Log 2026-11-18; CLAUDE.md (owner decision) |
| ASP proxies acquisition cost; add-on inferred as limit × 6/106 | assumption (i) in the report; **decision date not recorded** | Report Economic framework; CLAUDE.md |
| 8% add-on qualification rule and five-year duration | checked 2026-11-22 (owner-supplied) | Report assumption (iii) |
| Open Payments 2015–2024 (2014 has no NPI, 2013 not requested) | 2026-11-20 | Log 2026-11-20; CLAUDE.md |

## Not found in the repo, or different from the request (please read)

- **Rituximab rheumatology.** The slide plan says rituximab keeps rheumatology as a second stratum. The report records (owner confirmation, 2026-11-22) that
  rituximab rheumatology is **descriptive only** (25 events). Slides 8, 10 and 16 follow the report: oncology is the main analysis (982 at risk, 492 events),
  rheumatology is a grey descriptive branch, and the report's earlier both-strata feasibility count (1,349 and 517) is shown as a note.
- **Dates "Dec 1–2" for estimation and "Dec 7" for the presentation** are not in the repo; CLAUDE.md lists Dec 3, Dec 6 and Dec 10 and marks them not verified against the
  course page. Slide 18 shows the CLAUDE.md dates with that caveat and gives no estimation date.
- **"Stylized differentiated-product competition"** (slide 4) is the wording of the request; the report describes a stylized profit function and market-structure
  questions but does not use that phrase.
- **What each drug treats** (slide 3) is a general description written for the deck, not taken from the report.
- **Decision dates not recorded:** individual providers only; launch-year threshold of 11; ASP-as-cost assumption. The slides say so.
- **Slide 10** shows counts from different tables, so it is a funnel of definitions, not a strict subset chain (the slide says so).
- **Worker setup** (slide 7 source line): workers were set up manually by the owner; the exact setup steps were not recorded by Claude Code.

## Build and checks

- Vendored: `vendor/reveal/` (reveal.js 5.1.0: core, notes and math plugins), `vendor/katex/dist/` (KaTeX 0.16.11, woff2 fonts only). No CDN is used; the check script
  (`scripts/37_slides_check.js`) records zero non-file requests.
- `scripts/37_slides_check.js` opens the deck in headless Chromium (1920×1080), advances with the arrow keys only, screenshots every slide in its final state, and
  reports builds per slide, KaTeX errors, overflow and overlap with the source line; `--pdf` writes the print export.
- Figure on slide 12: `img/03_biosimilar_share_by_class_year.png` is a copy of `outputs/figures/03_biosimilar_share_by_class_year.png`.
