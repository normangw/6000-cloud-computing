# Scaling notes (single machine: EC2 t3.large, 7.6 GiB RAM, 4 GiB swap, Spark local[*], driver 3g)

Baseline for the Milestone 2 cluster comparison. All times are measured (`outputs/tables/09_runtime_log.csv`, `build_runtime.csv`).

| heaviest steps | input | time | output |
|---|---|---|---|
| Open Payments CSV to Parquet, 2024 | 8.97 GB CSV, 15,498,687 rows | 504 s (first run; 2023 took 227 s for 8.23 GB, so 504 s likely includes cold-start and the earlier concurrent job) | 443 MB Parquet |
| Part B full-file profile, 2022 / 2023 / 2024 | about 3.1 GB CSV, 9.7-9.8M rows each | 294 / 244 / 285 s | small CSVs |
| Open Payments CSV downloads, 2019-2022 | 3.3-7.4 GB each | 21-134 s (network, not Spark) | CSV deleted after verified conversion |

Other Open Payments conversions: 2019 160 s, 2020 80 s, 2021 195 s, 2022 215 s. Total conversion time 2019-2023: about 880 s. All nine analysis tables together: about 91 s (`build_runtime.csv`).

**Would fail in pandas on this machine (expected, not run).** The 9 GB Open Payments CSV (15.5M rows, 31 columns) cannot be loaded into 7.6 GiB RAM, since pandas text columns usually take several times the file size. Evidence from this machine: Spark caching that table reached a 4.6 GB JVM and was OOM-killed in the earlier session. The 3 GB Part B file (28 columns) is borderline to infeasible. The analysis tables (largest: 349,974 rows) and the class-code pulls (about 100K rows) are fine in pandas, which is how the EDA and QA read them.


## Milestone 2: one machine against a standalone cluster (2026-11-26; measured, aggregates only)

Job: `scripts/34_op_aggregation_job.py` (Open Payments payments by doctor, class and year; 117,174,368 rows read from S3, 7,205,845 doctor-year rows written to S3). Same script, three runs per configuration, 16 shuffle partitions. Full table, correctness result and cost: `docs/spark_cluster_onepage.qmd` (and `.pdf`). Raw numbers: `outputs/tables/spark_stage_times_<run-id>.csv` and `spark_job_<run-id>.json`.

| End to end (the write action = whole pipeline once), median (min-max) of 3 | seconds | speedup vs local[*] | vs 1 worker |
|---|---|---|---|
| local[*], one t3.large (2 vCPU), reading and writing S3 | 159.0 (157.8-163.1) | 1.00 | 0.95 |
| 1 worker (2 cores) | 150.3 (149.3-155.4) | 1.06 | 1.00 |
| 2 workers (4 cores) | 83.7 (82.0-86.1) | 1.90 | 1.79 |
| 3 workers (6 cores) | 64.0 (62.3-65.0) | 2.48 | 2.35 |

What scaled: aggregate and convert + join (derived stage times). What did not: the write to S3 (7.0 to 8.9 s, overlapping ranges) and the S3 read (1.95x on 3 workers); session start is a fixed 10 s. Stage times are derived by subtraction (Spark fuses stages), and the 3.6x on convert + join is above the core ratio, so it is not reliable. Not measured: worker memory and CPU, network, shuffle volume. The surplus workers in the 1- and 2-worker runs stayed registered but received no executor (core cap). Memory on the single machine: peak driver JVM RSS about 2.8 GB, lowest MemAvailable about 3.0 GB (local runs).
