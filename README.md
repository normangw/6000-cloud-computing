# OPAN: Part B drug choices, pharma payments and the ASP add-on

DSAN 6000 final project. We ask whether Medicare Part B drug choices are associated with (a) pharma payments to doctors and
(b) the ASP+6% add-on. Everything here is an **association, not proven causation**.

- **Design 1 (primary):** difference-in-differences around biosimilar launches; exposure is prior-year payments from the
  originator's manufacturer; outcome is a doctor's biosimilar share of class units.
- **Design 2 (exploratory):** the Oct 1 2022 IRA change (ASP+8% for qualifying biosimilars), as an event study.
- **Status:** Milestone 1 (descriptive EDA) only. No tests or estimates yet.

## View the results

- One-pager: [docs/eda_onepager.qmd](docs/eda_onepager.qmd)
- Figures: [outputs/figures/](outputs/figures/) (index: [docs/figures_index.md](docs/figures_index.md))
- Checks: [outputs/qa_report.md](outputs/qa_report.md); column meanings: [docs/DATA_DICTIONARY.md](docs/DATA_DICTIONARY.md)
- Summary tables: [outputs/tables/](outputs/tables/); run log: [docs/eda_log.md](docs/eda_log.md); how to run and restart: [docs/RUNBOOK.md](docs/RUNBOOK.md)

## Data is not in this repo

Raw files, Parquet tables and doctor-level data are kept out of git. The analysis tables and the Open Payments Parquet
(2019-2024) are in a private S3 bucket (layout in `docs/RUNBOOK.md` and `configs/paths_s3.yaml`); the raw downloads stay on the
analysis machine. Table schemas are in `data/analysis/schemas/` and `data/analysis/README.md`.

## Code

`src/opan/` (package), `scripts/` (numbered pipeline steps), `tests/` (`pytest`), `configs/` (drug classes and paths).
Install: `python3 -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]"`.
