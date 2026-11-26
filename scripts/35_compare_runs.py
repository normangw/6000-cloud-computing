"""Correctness check between two runs of scripts/34_op_aggregation_job.py (e.g. cluster vs local output).

Reads both output folders, full-outer-joins on (npi, year) and reports AGGREGATES ONLY: row counts, rows only on one side, number
of cells that differ (absolute difference above 1e-6 times max(1, |value|)), and column sums on both sides. Writes a small CSV
(no NPI or doctor-level value). Runs with --master local[*] (or a standalone master). Existing files are never overwritten.
"""
import argparse, os, sys
from pathlib import Path
from pyspark.sql import SparkSession, functions as F

ap = argparse.ArgumentParser()
ap.add_argument("--a", required=True); ap.add_argument("--b", required=True); ap.add_argument("--label", required=True)
ap.add_argument("--master", default="local[*]"); ap.add_argument("--jars", default=""); ap.add_argument("--region", default="us-east-1")
ap.add_argument("--results-dir", default="outputs/tables")
a = ap.parse_args()
out = Path(a.results_dir) / f"spark_compare_{a.label}.csv"
if out.exists():
    sys.exit(f"{out} exists; refusing to overwrite")
b = (SparkSession.builder.master(a.master).appName("opan_compare").config("spark.driver.memory", os.environ.get("OPAN_DRIVER_MEMORY", "3g"))
     .config("spark.sql.shuffle.partitions", "16").config("spark.ui.enabled", "false").config("spark.hadoop.fs.s3a.endpoint.region", a.region))
if a.jars:
    b = b.config("spark.jars", a.jars)
spark = b.getOrCreate(); spark.sparkContext.setLogLevel("ERROR")
A, B = spark.read.parquet(a.a), spark.read.parquet(a.b)
cols = [c for c in A.columns if c not in ("npi", "year")]
assert sorted(A.columns) == sorted(B.columns), "different columns"
rows = []
tot = A.agg(F.count("*").alias("n"), F.countDistinct("npi").alias("d")).collect()[0], B.agg(F.count("*").alias("n"), F.countDistinct("npi").alias("d")).collect()[0]
rows += [("rows_a", tot[0]["n"]), ("rows_b", tot[1]["n"]), ("distinct_npi_a", tot[0]["d"]), ("distinct_npi_b", tot[1]["d"])]
ka, kb = A.select("npi", "year"), B.select("npi", "year")
rows += [("keys_only_in_a", ka.join(kb, ["npi", "year"], "left_anti").count()), ("keys_only_in_b", kb.join(ka, ["npi", "year"], "left_anti").count())]
inner = A.alias("a").join(B.alias("b"), ["npi", "year"], "inner")
agg = []
for c in cols:
    da = F.col(f"a.{c}"); db = F.col(f"b.{c}")
    agg.append(F.sum(F.when((da.isNull() != db.isNull()) | (F.abs(F.coalesce(da, F.lit(0.0)) - F.coalesce(db, F.lit(0.0))) > 1e-6 * F.greatest(F.lit(1.0), F.abs(F.coalesce(da, F.lit(0.0))))), 1).otherwise(0)).alias(f"diff__{c}"))
r = inner.agg(F.count("*").alias("rows_matched"), *agg).collect()[0].asDict()
rows += [(k, v) for k, v in r.items()]
sa = A.agg(*[F.sum(c).alias(c) for c in cols]).collect()[0].asDict(); sb = B.agg(*[F.sum(c).alias(c) for c in cols]).collect()[0].asDict()
for c in cols:
    rows += [(f"sum_a__{c}", sa[c]), (f"sum_b__{c}", sb[c])]
with open(out, "x") as fh:
    fh.write("check,value\n")
    for k, v in rows:
        fh.write(f"{k},{v}\n")
bad = {k: v for k, v in rows if (k.startswith("diff__") or k.startswith("keys_only")) and v}
print("rows_a", tot[0]["n"], "rows_b", tot[1]["n"], "rows_matched", r["rows_matched"], "| differences:", bad if bad else "none")
spark.stop()
