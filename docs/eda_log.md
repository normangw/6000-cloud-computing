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

## 2026-11-18 Resume session: state audit and path fix
- FOLDERS (do not confuse): all project data/code/outputs live under ~/6000-cloud-computing. ~/opan_project is a stale separate repo (no commits) that holds ONLY raw/op_general_2023 (the complete 2023 Open Payments CSV, 8,231,891,293 bytes, verified by stat). configs/paths.yaml still says base=/home/ubuntu/opan_project and was NOT edited.
- Cause of the earlier Open Payments rerun crash: it read data/interim/op_2024/... under the stale base (FILE_NOT_EXIST). The partial 2023 CSV (7,224,053,760 bytes) in ~/6000-cloud-computing/raw/op_general_2023 is a duplicate; kept, owner may delete it after the 2023 Parquet row-count check.
- Fix (owner chose option 1): src/opan/config.py reads env OPAN_BASE (unset = unchanged) and env OPAN_OP_CSV_DIR_<year> (per-source CSV folder, used by openpayments.dirs). Runs use: OPAN_BASE=/home/ubuntu/6000-cloud-computing OPAN_OP_CSV_DIR_2023=/home/ubuntu/opan_project/raw/op_general_2023 PYTHONPATH=/home/ubuntu/6000-cloud-computing/src
- The venv's editable install (.pth) and script shebangs point to /home/ubuntu/opan_project/src, which has no code; I did not rewrite the venv, so PYTHONPATH is set instead.
- Added tests/test_paths.py (base, inputs, dirs, class_npis, op_2024 parquet, complete 2023 CSV size, default base unchanged when OPAN_BASE unset). pytest: 21 passed.
- 2023 CSV size check: 8,231,891,293 bytes = expected (PASS).
- Swap check: 0 B. STOPPED before any Spark job per owner rule; waiting for owner to enable swap. No jobs launched, no downloads.

## 2026-11-18 15:21 Launch: Open Payments chain (jobs a, b, b2)
- Swap enabled by owner: 4 GiB (free -h shows Swap 4.0Gi), added to /etc/fstab.
- Backed up the prior 2024 summary CSVs (copy) to outputs/tables/_prev_20261118/ before the rebuild overwrites them.
- Command (detached, one chain, one Spark job at a time, driver 3g, shuffle partitions 16): scripts/03_openpayments.py --years 2024 2023, then --years 2022 2021 2020 2019 --delete-csv. Env: OPAN_BASE, OPAN_OP_CSV_DIR_2023, PYTHONPATH, OPAN_DRIVER_MEMORY=3g. Log: docs/logs/op_chain_20261118_1521.log. Start time: 2026-11-18 15:21:08. Delete-csv only fires after the verified row-count in convert(); a mismatch raises before the delete.
- Actual PIDs: bash 5487, python 5491 (JVM 5501), started 15:21:08 UTC, driver 3g. Job a (2024 summaries) running first.

## 2026-11-18 Open Payments chain progress (single-machine baseline, t3.large, driver 3g, swap 4 GiB)
| year | rows (verified csv=parquet) | download s | csv->parquet s | CSV bytes |
|---|---|---|---|---|
| 2024 | 15,498,687 | pre-existing | 504.2 (earlier run) | 8,970,316,799 |
| 2023 | 14,734,121 | pre-existing | 227.4 | 8,231,891,293 |
| 2022 | 13,322,266 | 127.4 | 215.2 | 7,439,205,273 |
| 2021 | 11,558,469 | 133.5 | 195.2 | 6,463,248,098 |
- 2024 summaries rebuilt (15:22), 2023/2022/2021 summaries and class-NPI Parquet written. 2020 converting at 15:51; 2019 next. CSVs for 2022 and 2021 deleted only after the verified row count (the one allowed deletion).
- The first progress monitor (tr buffering) was silent for 30 min by my filter mistake, not because of a job problem; replaced by a polling watcher.

## 2026-11-18 16:01 Open Payments chain finished; Step 3-4 table build launched
- CHAIN_B2_DONE 16:00:04 UTC. All six years converted with verified row counts (no FAILED lines): 2019 10,558,933 (dl 71.5 s, conv 159.9 s); 2020 5,851,438 (dl 21.2 s, conv 80.1 s). CSVs for 2019-2022 deleted after verification; 2023 and 2024 CSVs kept. Disk after chain: 33 GB free.
- Code descriptions confirmed from Part B HCPCS_Desc before applying conversions: J2505 "pegfilgrastim, 6 mg" (x12 -> 0.5 mg units), J9310 "rituximab, 100 mg" (x10 -> 10 mg units). Q5113/Q5146 not in the pulls (dropped).
- Code edits: build_tables.py now logs STEP rows/seconds per table to outputs/tables/build_runtime.csv and adds doctor_class_year.payments_prior_year_available.
- Launch: scripts/04_build_tables.py (final output data/analysis/, trial folder untouched), driver 3g, sample_1pct seed 42 (F.rand(42) on distinct NPIs). Log docs/logs/build_tables_20261118_1601.log. PID 25763.

## 2026-11-18 Tables built; manufacturer lookup; QA
- Build finished (log docs/logs/build_tables_20261118_1601.log). Rows / seconds: lookup_class_codes 31 / 7.7; lookup_manufacturers 55 / 1.1; asp_quarterly 7,081 / 1.2; product_year 181 / 15.4; payments_doctor_year 58,329 / 20.6; payments_doctor_class_year 349,974 / 25.6; doctor_class_year 97,666 / 13.1; class_year 71 / 3.1; sample_1pct 1,096 rows, 151 doctors (seed 42) / 2.8. Per-step file: outputs/tables/build_runtime.csv. Output: data/analysis/ (trial folder untouched, not reused).
- lookup_manufacturers source = "open_payments_brand_naming_rows" (provisional; Purple Book not obtained). Ambiguous makers listed in outputs/tables/lookup_manufacturers_ambiguous.csv: Amgen (originator for pegfilgrastim, biosimilar maker for bevacizumab, infliximab, rituximab, trastuzumab); Amneal (role 'both' in bevacizumab; only filgrastim "originator" with 10 rows, suspect, while Amgen has no filgrastim row); Celgene, Roche AG, Chugai rituximab originator links on 7-31 rows (co-mention risk: a payment row can list up to 5 products).
- QA: `cd /tmp && .venv/bin/python -I scripts/06_qa.py ~/6000-cloud-computing` -> outputs/qa_report.md plus outputs/tables/qa_*.csv. Result: 15 PASS, 0 FAIL, 6 INFO. Key numbers: all keys unique; unit totals reconcile with raw Part B (max diff 0.000000%, lookup mapping shared with the build so the check tests the filters and sums, not the mapping); Part B->ASP match 100% of codes and units 2022-2024; Part B NPI -> Open Payments any payment row 86.6% (2019), 79.5% (2020), 85.7% (2021), 87.7% (2022), 88.7% (2023), 88.2% (2024); prior-year payment columns null (not zero) for 2013-2019, available 2020-2024; 2,665 doctors with >=2 pre-2022 and >=2 post-2022 years (trastuzumab only 14).
- 2026-11-18 16:05 EDA run 1: sections inventory, drug, asp, op, manuf, joins, preview, scaling OK; partb FAILED because partb_quality_*_benes_summary/hist were never produced (the earlier profile job died in the OOM incident). Fix: scripts/01b_partb_profile_ondisk.py runs profile_year on the three CSVs already on disk (raw/partb_full_2022-2024), no download, no delete; 2023/2024 old profile CSVs copied to outputs/tables/_prev_20261118 first. 2016-2021 profiles NOT rebuilt (would need ~3 GB download each; not authorised now). Log docs/logs/partb_profile_ondisk_20261118_1605.log, driver 3g.
- 2026-11-18 16:11 Profile run 1 FAILED on 2022: approxQuantile in partb.profile_year got int 0 and 1 in the probability list (Java ClassCastException; same call crashed the earlier session). Fix: floats 0.0 and 1.0 (src/opan/partb.py line 94). Stopped my job by PID, relaunched: docs/logs/partb_profile_ondisk_20261118_1611_run2.log
- 2026-11-18 16:26 Profile run 2 OK: 2022 (9,755,427 rows, 294 s), 2023 (9,660,647, 244 s), 2024 (9,781,673, 285 s). Re-ran eda section partb: docs/logs/eda_partb_20261118_1625.log
- 2026-11-18 16:26 EDA BUG found before the one-pager: the top-vs-bottom payment quartile in eda.outcome_preview labelled every doctor 'top' when the class-year 75th percentile was $0 (filgrastim 99.4% zero payments: 3,034 zero-pay rows in 'top'; bevacizumab 1,891; trastuzumab 207). It inflated the top group's biosimilar share. Fix: top needs payment > 0 and >= p75. Old 08 quartile CSV/figure copied to outputs/tables/_prev_20261118, section rerun.

## 2026-11-18 Step 7 EDA outputs, docs, scaling
- Ran scripts/05_eda.py (all sections) then partb, preview (twice after fixes) and scaling again. Outputs: outputs/tables/0*_*.csv (41 files), outputs/figures/ (5 PNG, 150 dpi), docs/figures_index.md, docs/eda_onepager.md, docs/scaling_notes.md.
- Fixes found while reviewing: (1) quartile 'top' group bug (see above); (2) figure 08 fractional-year x axis and unclear title; (3) added within-class table 08_biosimilar_share_top_vs_bottom_by_class_year.csv because the pooled gap is class-mix driven. One-pager numbers corrected to match files (88.7% for 2023; vaccine/org shares are 2024).
- Docs written: docs/DATA_DICTIONARY.md (102 columns, checked against schema JSON), data/analysis/README.md (build order, rerun, PySpark/pandas/R loaders). Schema JSON per table: data/analysis/schemas/.
- SKIPPED: Part B full-file profiles for 2016-2021 (new ~3 GB downloads each, not authorised this session); Spark NLP not installed or run (Contextual_Information check: verdict NO; mean non-blank share 6.5%, median length 18); S3 steps (no bucket); Purple Book lookup (no link).
- Cleanup owed by owner: partial 2023 CSV in ~/6000-cloud-computing/raw/op_general_2023 (7.2 GB duplicate) can be deleted; 2023 and 2024 OP CSVs and Part B 2022-2024 CSVs remain in raw/ (about 33 GB free after chain).

## 2026-11-18 17:28 S3 upload, config switch, cleanup (owner-authorized)
- AWS: aws-cli 2.36.42; sts get-caller-identity OK (account 251214821740, assumed role LabRole on this instance, no keys stored or written); bucket gw341-dsan6000-partb-2026-251214821740-us-east-1-an listable (us-east-1). No bucket was created or deleted.
- Upload (aws s3 sync, no --delete, 30 s total): data/analysis/ -> analysis/ ; data/interim/op_<y>/ -> interim/open_payments/op_<y>/ and op_class_<y>.parquet/ -> interim/open_payments/op_class_<y>.parquet/ for 2019-2024. Contents checked first: no person-name or address columns (name_1..5 are drug product names, maker_name is a company); doctor ID (npi) present as join key only. analysis/sample_1pct.csv is the only CSV in the bucket (analysis output, not a raw CSV). No raw CSV, .pem, zip uploaded.
- Verified (aws s3 ls --recursive --summarize vs local, 13 prefixes): all MATCH. analysis 104 objects / 11,258,456 B. Bucket total 178 objects / 2,210,261,642 B.
- Added configs/paths_s3.yaml (new; paths.yaml untouched, mode local, s3a block commented), env OPAN_PATHS selects it (src/opan/config.py paths_name(); spark.py uses it); OPAN_BASE now ignored in s3 mode. env.sh (local, not in git) and docs/RUNBOOK.md written. The S3A jars/credentials provider for Spark are UNTESTED (Milestone 2).
- Deleted (owner-authorized, exactly these three): (a) partial 2023 CSV raw/op_general_2023/*.csv 7,224,053,760 B (confirmed != 8,231,891,293); (b) data/interim/trial_analysis/ 3.2 MB; (c) complete 2023 CSV ~/opan_project/raw/op_general_2023/*.csv 8,231,891,293 B, after the 2023 Parquet was verified: 14,734,121 rows locally (= conversion log) and 4 objects / 455,927,094 B identical in S3. df -h /: used 64G -> 50G, free 33G -> 47G (14 GB freed). Empty folder ~/opan_project/raw/op_general_2023 left in place.
- Test changed: tests/test_paths.py now accepts a missing 2023 CSV when the 2023 Parquet exists. pytest: 22 passed.
- NOT deleted, awaiting owner decision: Part B full-file CSVs raw/partb_full_2022 (3,066,783,950 B), 2023 (3,062,332,720 B), 2024 (3,250,282,192 B), total about 9.4 GB.

## 2026-11-18 17:30 GitHub prep (branch milestone-1-eda, nothing committed or pushed yet)
- Repo: ~/6000-cloud-computing (existing repo, main at 958c135, no other branches; origin was https, switched to git@github.com:normangw/6000-cloud-computing.git). No second repo. git fetch over https failed non-interactively (private repo, no credentials, as expected); remote branches and main history on GitHub not yet listed.
- Already-tracked files scanned: no .pem, .env, secret, .parquet or .csv tracked. (Tracked build artifact src/opan.egg-info and tracked outputs/*.out logs left as they are; the two modified .out files are not staged.)
- Created branch milestone-1-eda from main. .gitignore rewritten: data/* with exceptions for data/analysis/README.md and schemas/, raw/, *.parquet, sample_1pct*, *.zip, *.pem, *.key, .env*, credentials*, env.sh, .venv, *.csv except outputs/tables/*.csv. CLAUDE.md is no longer ignored (owner asked for it to be committed; it was ignored in commit 76c843f).
- CSV scan (all 105 outputs/tables/*.csv, full files): no column named npi/name/address/profile_id/record_id or similar, and no 10-digit ID-like values except byte-count columns. A coarse first scan flagged 15 files (null_npi_rows, duplicate_key_groups_NPI_HCPCS_POS, first_year_nonzero_units, size_bytes/bytes): all aggregates, verified by value. 23 of the CSVs contain a maker_name column (company names of paying manufacturers, not people).
- Staged: 146 files (138 new, 8 modified), 1.53 MB, largest 182 KB; none over 25 MB. Secret-pattern grep (AKIA, aws_secret, PRIVATE KEY, ghp_, github_pat_, xox, session token) on staged diff: no match. Not staged: outputs/op_phases_run2.out, outputs/partb_profile.out, outputs/tables/_prev_20261118/, outputs/tables/*contextual_examples*.txt.
- Wrote README.md (summary, how to view results, data is in S3 not in repo).
- Deploy key: ed25519 at ~/.ssh/github_deploy (no passphrase, mode 600), ssh config entry for github.com (IdentitiesOnly, StrictHostKeyChecking accept-new). Public key printed to owner; fingerprint SHA256:tb14AzcbwvlcJbKP/jMyteOaTMoSY8tG4bS/AbP1CA8. Private key never printed.
- git user.name and user.email are UNSET: asked owner. Waiting for: identity, and confirmation the deploy key is added with write access.
