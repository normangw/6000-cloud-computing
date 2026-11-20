# data/analysis: analysis-ready Parquet tables

Built 2026-11-18, extended 2026-11-20, from Part B (class-code pulls, 2013-2024; 2013 has no filgrastim rows, so filgrastim starts in 2014),
ASP payment limit files (2019Q1-2024Q4, 24 quarters, no gap) and Open Payments general payments (2015-2024; 2013-2014 skipped,
the 2014 file has no NPI). Column meanings: [docs/DATA_DICTIONARY.md](../../docs/DATA_DICTIONARY.md). Checks:
[outputs/qa_report.md](../../outputs/qa_report.md). Schema JSON per table: `schemas/<table>.json`.

Associations only. These tables hold no estimates or tests.

## Tables

| table | rows | key |
|---|---|---|
| lookup_class_codes | 31 | hcpcs |
| lookup_manufacturers (provisional) | 55 | maker_id + drug_class |
| asp_quarterly | 7,081 | hcpcs + quarter |
| product_year | 181 | hcpcs + year |
| payments_doctor_year | 58,329 | npi + year |
| payments_doctor_class_year | 349,974 | npi + drug_class + year |
| doctor_class_year (partitioned by year) | 97,666 | npi + drug_class + year |
| class_year | 71 | drug_class + year |
| sample_1pct (`.csv` and `sample_1pct_parquet/`) | 1,096 (151 doctors, seed 42) | npi + drug_class + year |

## Added 2026-11-20: Open Payments 2015-2024, ASP 2021 (new dated folders; the 2026-11-18 tables are kept)

| table | rows | note |
|---|---|---|
| asp_quarterly_20261120_pb_2019_2024 | 16,363 | 14,416 rows below plus 2022Q1, Q2, Q3 (1,947 rows; direct CMS downloads); 24 quarters 2019Q1-2024Q4, no gap; no 8% flag before 2022Q4; 93 AMP-based rows in 2019-2020 and 2022Q1-Q3, none on class codes |
| asp_quarterly_20261120_pb_2019on | 14,416 | 9,627 rows below plus the eight 2019-2020 quarters (4,789 rows); 2019Q1-Q4, 2020Q1-Q4, 2021Q1-Q4, 2022Q4-2024Q4; no 8% flag before 2022; 69 AMP-based rows in 2019-2020 |
| asp_quarterly_20261120_pb | 9,627 | original 7,081 rows plus 2021Q1-Q4; no 8% flag in 2021; `product_year` and the Design 2 flag were not rebuilt |
| lookup_manufacturers_20261120_pb | 153 | 138 old rows unchanged plus 15 from manufacturers seen only in 2015-2018 |
| payments_doctor_year_20261120_pb | 98,365 | years 2015-2024; 2019-2024 identical to the 2026-11-18 table (one tied label) |
| payments_doctor_class_year_20261120_pb | 590,190 | same, within class |
| doctor_class_year_20261120_pb (partitioned by year) | 97,666 | prior-year exposure for outcome years 2016-2024 |

Also `outputs/tables/launch_year_by_code_20261120.csv`. `class_year` and `sample_1pct` were not rebuilt.

## Added 2026-11-18: Purple Book family-rule tables (new dated folders; the originals above are kept)

| table | rows | note |
|---|---|---|
| lookup_manufacturers_purplebook_20261118 | 28 | strict exact-name matches only |
| lookup_manufacturers_20261118_pb | 138 | strict + same corporate family (128 main rows) + 10 partner rows (`partner_added = true`) |
| payments_doctor_year_20261118_pb | 58,329 | adds `payments_from_biosimilar_makers_incl_partners` |
| payments_doctor_class_year_20261118_pb | 349,974 | same, within class |
| doctor_class_year_20261118_pb (partitioned by year) | 97,666 | adds `payments_prior_year_from_biosimilar_makers_incl_partners`; units unchanged |

Use the `_pb` tables for exposure. `sample_1pct` still carries the old payment columns. Partners (Organon, Merck, Teva, Coherus, Mylan) never enter the main columns. Build: `scripts/08_purplebook_lookup.py`, `scripts/09_rebuild_pb_family.py`; QA: `scripts/06_qa.py <root> 20261118_pb`.

## Read this before using the payment columns

- Open Payments years loaded: **2015-2024** (2013 not requested; 2014 skipped because its file has no recipient NPI). The 2015 file uses
  older column names, mapped to the 2019+ names on load (`Physician_NPI` to `Covered_Recipient_NPI`, `Physician_Profile_ID` to
  `Covered_Recipient_Profile_ID`, `Physician_Specialty` to `Covered_Recipient_Specialty_1`, drug name and NDC columns by pattern; indicator columns null).
  392 payment rows in 2015 have impossible dates (left as is).
- `payments_prior_year_*` use the previous year's payments, so they are filled for outcome years **2016-2024**
  (`payments_prior_year_available = true`). For 2013-2015 they are **null, not zero**. Use the `*_20261120_pb` tables for this.
- **Launch year** = first year with at least 11 doctors billing the code (not the real launch date). Bevacizumab, rituximab and trastuzumab
  have four outcome years before launch with exposure (2016-2019); the biosimilar share is zero in every payment group then.
- Outcome 2021 uses 2020 payments, which carry a COVID-shaped dip.
- Payments are linked by paying manufacturer. The `_pb` tables use the Purple Book (applicants are license holders) with a same-family rule.
  Exposure stays coarse: Amgen is originator in filgrastim and pegfilgrastim and biosimilar maker in four classes (never both within a class).
- Pegfilgrastim (`low_confidence`) is in descriptive tables and Design 1 but not in Design 2 treatment or intensity.

## Build order and rerun

Each step writes a new table and reads only earlier ones. One Spark job at a time (EC2 t3.large, 4 GiB swap, driver 3g).

1. `scripts/03_openpayments.py --years 2024 2023` then `--years 2022 2021 2020 2019 --delete-csv`: CSV to Parquet (`data/interim/op_<year>/full.parquet`),
   class-doctor files (`data/interim/op_class_<year>.parquet`), summaries (`outputs/tables/op_<year>_*.csv`). Runtime log: `outputs/tables/op_runtime.csv`.
2. `scripts/04_build_tables.py`: writes, in order, lookup_class_codes, lookup_manufacturers, asp_quarterly, product_year,
   payments_doctor_year, payments_doctor_class_year, doctor_class_year, class_year, sample_1pct. Per-step rows and seconds: `outputs/tables/build_runtime.csv`.
3. `python -I scripts/06_qa.py <project_root>` writes `outputs/qa_report.md`; `scripts/07_data_dictionary.py <project_root>` writes the dictionary.

To rebuild, write to a new folder (the scripts refuse to overwrite the QA report and dictionary; `04_build_tables.py` replaces tables
inside `data/analysis/`, so move the old folder first). Environment used:

```bash
cd ~/6000-cloud-computing && . .venv/bin/activate
export PYTHONPATH=$PWD/src OPAN_BASE=$PWD OPAN_DRIVER_MEMORY=3g
export OPAN_OP_CSV_DIR_2023=/home/ubuntu/opan_project/raw/op_general_2023   # only if 2023 CSV is re-read
setsid nohup python scripts/04_build_tables.py > docs/logs/build_tables_$(date +%Y%m%d_%H%M).log 2>&1 &
```

`PYTHONPATH` is set because the venv's editable install points at the old `~/opan_project` folder.

## Loaders

PySpark (local, or swap the path for `s3a://<bucket>/...` once a bucket exists):

```python
from pyspark.sql import SparkSession
spark = SparkSession.builder.master("local[*]").config("spark.driver.memory", "3g").getOrCreate()
dcy = spark.read.parquet("data/analysis/doctor_class_year")      # `year` comes from the partition folder
cy = spark.read.parquet("data/analysis/class_year")
```

pandas (needs pyarrow):

```python
import pandas as pd
dcy = pd.read_parquet("data/analysis/doctor_class_year")
dcy["year"] = dcy["year"].astype(int)
smp = pd.read_csv("data/analysis/sample_1pct.csv", dtype={"npi": str})   # keep NPI as text
```

R:

```r
library(arrow); library(dplyr)
# Spark writes each table as a folder of part files, so use open_dataset() (read_parquet() takes a single file)
dcy <- open_dataset("data/analysis/doctor_class_year") |> collect()   # `year` comes from the partition folder
cy  <- open_dataset("data/analysis/class_year") |> collect()
```

