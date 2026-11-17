# EDA log (Milestone 1)  started 2026-11-17
Rules: Spark local[*] only; descriptive only; every command and result logged here. Feasibility log: docs/feasibility_log.md (copy; original left in place).

## Step 0: scaffold
- `df -h .`: 96G total, 64G free. `free -g`: 7 GB total, 5 GB available. (min free disk allowed: 15 GB)
- ~/opan_project was NOT a git repo -> `git init -b main` (no commits made). CLAUDE.md, pyproject.toml, .gitignore, configs/, docs/ did not exist.
- Created folders: configs src/opan scripts(existing) notebooks tests data/interim data/analysis outputs/tables outputs/figures docs. Symlink data/raw -> ../raw. Copied feasibility_log.md to docs/.
- pyspark: 4.3.0 exists on PyPI, same as the local Spark distribution used in feasibility -> pinned pyspark==4.3.0.
- wrote pyproject.toml, .gitignore, configs/paths.yaml, configs/classes.yaml, src/opan/{__init__,config,spark,classes,qa}.py

## Open Payments URL check (range requests, no downloads)
Pattern `https://download.cms.gov/openpayments/PGYR<YYYY>_P06302026_06032026/OP_DTL_GNRL_PGYR<YYYY>_P06302026_06032026.csv`:
- 2019: 206, 5,951,024,439 bytes | 2020: 206, 3,284,739,477 | 2021: 206, 6,463,248,098 | 2022: 206, 7,439,205,273 | 2023: 206, 8,231,891,293 | 2024: 206, 8,970,316,799 (feasibility)
- 2016, 2017, 2018: 404 with that pattern.
- openpaymentsdata.cms.gov (data.json, downloads page): HTTP 403 "Access Denied" to scripted requests. I did NOT try to disguise the client to get past it.
- Web search suggested `PGYR18_P063021/OP_DTL_GNRL_PGYR2018_P06302021.csv` (and 2016/2017 analogues): 404 for all three. WebFetch of the downloads page returned no links (page is rendered in the browser).
- DECISION: Open Payments years loaded = 2019-2024. 2016-2018 = NOT AVAILABLE until owner supplies exact links (archived datasets page). Log result honestly in one-pager.
- built data/interim/class_npis.parquet: individual NPIs billing any class code (incl legacy) in Part B 2013-2024, used to filter Open Payments years

## Open Payments pipeline (src/opan/openpayments.py, scripts/03_openpayments.py)
- Smoke test on a 3,000-line slice of the 2024 CSV (throwaway year label 9999, files deleted afterwards): convert + summaries + class filter ran. Found and fixed one bug (Spark cannot sum a boolean; cast to int). pandas pinned <3 (PySpark warns it does not fully support pandas 3.x).
- Per-year steps: download (resumable curl, refuses if free disk after download < 15 GB) -> Parquet with only needed columns (no names/addresses; Contextual_Information kept as length + a redacted random 0.05% sample: capitalized words and digits masked in Spark so raw text is never written) -> row count verified with Spark Observation during write -> summary tables (outputs/tables/op_<year>_*.csv) -> class-NPI-filtered Parquet data/interim/op_class_<year>.parquet.
- LAUNCH: `nohup bash -c "python scripts/03_openpayments.py --years 2024 2023 ; python scripts/03_openpayments.py --years 2022 2021 2020 2019 --delete-csv" > outputs/op_phases.out` (driver 4g). Phase A = 2024 (existing CSV, kept) + 2023 (CSV kept). Phase B = 2022, 2021, 2020, 2019 (CSV deleted after verified conversion). 2016-2018: links not found (see above).
- While this runs, other Spark work uses OPAN_DRIVER_MEMORY=1g to avoid exhausting the 7 GB machine.
- wrote tests/test_classes.py (mapping, legacy conversions x12 and x10, dropped codes, pegfilgrastim low-confidence flag), tests/test_keys.py (key uniqueness helper + (Rndrng_NPI, HCPCS_Cd, Place_Of_Srvc) unique in every pulled Part B year). `pytest`: 13 passed.
- created docs/stats_cheatsheet.md (placeholder only, did not exist), CLAUDE.md (did not exist). Milestone dates in CLAUDE.md are marked unverified (no course-page link available to me).

## Part B full-file quality pass (src/opan/partb.py, scripts/01_partb.py)
Why: class-code pulls (100k rows) cannot show file-wide quality (vaccine/organization share, key uniqueness, missing values, small-cell threshold). New download is justified; yearly CSVs 2016-2024 are 2.99-3.25 GB each (27.9 GB total), processed one at a time and deleted after profiling (raw/partb_full_<year>/). URLs from the saved catalog. 2013-2015 not profiled (class pulls only).
- Launch: `OPAN_DRIVER_MEMORY=1g nohup python scripts/01_partb.py --years 2016 ... 2024 > outputs/partb_profile.out` concurrently with the Open Payments chain (that conversion is single-threaded, JVM RSS about 0.9 GB at launch; MemAvailable 5.2 GB; disk 61 GB free).

## Manufacturer lookup source (step 6): Purple Book NOT obtained
- https://purplebooksearch.fda.gov/index.cfm?event=downloads -> 404 to curl. Web search found https://purplebooksearch.fda.gov/downloads (monthly CSV/XLSX files) but the page is not machine-readable for me. WebFetch claimed `https://www.accessdata.fda.gov/drugsatfda_docs/PurpleBook/2026/purplebook-search-October-data-download.csv`; range request returned 302 -> 404. Tried 6 variants of month/capitalization/year: all 302 -> 404. I did not escalate (no browser spoofing).
- FALLBACK per instructions: build lookup from Open Payments manufacturer names, using payment rows that name each class brand (outputs/tables/op_<year>_class_named_by_maker.csv). Owner can supply the exact Purple Book CSV link or file to replace this.

## Incident 22:34 (OOM) and recovery
- The kernel OOM-killed the Open Payments Spark JVM (`Out of memory: Killed process 43574 (java) ... anon-rss 4.6 GB`) while the Part B profile job (1g driver) ran alongside, on a 7.8 GB machine with no swap. Trigger: summarize() cached the full 15.5M-row table in memory. The Python parent hung on the dead JVM (Py4J "Connection refused").
- The previous Claude session also ended; its 4 monitor watches were stopped. The nohup jobs were not affected by that (the Part B job kept running).
- State at recovery: 2024 Open Payments Parquet complete (convert verified, 504 s, 15,498,687 rows); 2024 summary CSVs partial (rewritten by the rerun); 2023 OP CSV partially downloaded (7.22 of 8.23 GB at recovery, kept and resumable); op_class_2024 not yet written.
- My own mistake during recovery: `pkill -f op_general_2023` matched my own shell command line and killed it (exit 144), so the first recovery attempt did nothing past the kill. Redone without pkill.
- FIX: removed `.cache()` and `unpersist()` from summarize() (Parquet reads are fast and column-pruned). Relaunched the Open Payments chain with OPAN_DRIVER_MEMORY=2500m while the Part B job runs; Part B untouched.
- Lesson for the scaling notes: on a 7.8 GB machine, a 4 GB Spark driver plus a second 1 GB job already triggers an OOM kill; caching a 15M-row, 31-column table does not fit.
