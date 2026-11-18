# Scaling notes (single machine: EC2 t3.large, 7.6 GiB RAM, 4 GiB swap, Spark local[*], driver 3g)

Baseline for the Milestone 2 cluster comparison. All times are measured (`outputs/tables/09_runtime_log.csv`, `build_runtime.csv`).

| heaviest steps | input | time | output |
|---|---|---|---|
| Open Payments CSV to Parquet, 2024 | 8.97 GB CSV, 15,498,687 rows | 504 s (first run; 2023 took 227 s for 8.23 GB, so 504 s likely includes cold-start and the earlier concurrent job) | 443 MB Parquet |
| Part B full-file profile, 2022 / 2023 / 2024 | about 3.1 GB CSV, 9.7-9.8M rows each | 294 / 244 / 285 s | small CSVs |
| Open Payments CSV downloads, 2019-2022 | 3.3-7.4 GB each | 21-134 s (network, not Spark) | CSV deleted after verified conversion |

Other Open Payments conversions: 2019 160 s, 2020 80 s, 2021 195 s, 2022 215 s. Total conversion time 2019-2023: about 880 s. All nine analysis tables together: about 91 s (`build_runtime.csv`).

**Would fail in pandas on this machine (expected, not run).** The 9 GB Open Payments CSV (15.5M rows, 31 columns) cannot be loaded into 7.6 GiB RAM, since pandas text columns usually take several times the file size. Evidence from this machine: Spark caching that table reached a 4.6 GB JVM and was OOM-killed in the earlier session. The 3 GB Part B file (28 columns) is borderline to infeasible. The analysis tables (largest: 349,974 rows) and the class-code pulls (about 100K rows) are fine in pandas, which is how the EDA and QA read them.
