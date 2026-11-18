"""Open Payments rows by payment month for 2019-2021 (descriptive). One Spark job; reads only 5 columns of the interim Parquet.
Writes NEW files: outputs/tables/op_monthly_20261118.csv, op_date_quality_20261118.csv (refuses to overwrite)."""
import sys, time
from pathlib import Path
import pandas as pd
from pyspark.sql import functions as F
from opan import config
from opan.spark import get_spark

T = Path(config.base()) / "outputs/tables"
o1, o2 = T / "op_monthly_20261118.csv", T / "op_date_quality_20261118.csv"
for p in (o1, o2):
    if p.exists(): sys.exit(f"{p} exists; refusing to overwrite")
t0 = time.time(); spark = get_spark("op_monthly")
mon, qual = [], []
for y in (2019, 2020, 2021):                      # one year at a time
    df = (spark.read.parquet(str(Path(config.base()) / f"data/interim/op_{y}/full.parquet"))
          .select("pay_date", "maker_id", "npi", "amount", "program_year")
          .withColumn("d", F.to_date("pay_date", "MM/dd/yyyy")))
    m = (df.filter(F.col("d").isNotNull()).groupBy(F.year("d").alias("pay_year"), F.month("d").alias("month"))
           .agg(F.count("*").alias("rows"), F.countDistinct("maker_id").alias("distinct_makers"), F.countDistinct("npi").alias("distinct_npis"),
                F.sum("amount").alias("usd")).withColumn("program_year", F.lit(y)).orderBy("pay_year", "month").toPandas())
    mon.append(m)
    q = df.agg(F.count("*").alias("rows"), F.sum(F.col("d").isNull().cast("int")).alias("null_or_bad_date"),
               F.sum((F.year("d") != F.col("program_year").cast("int")).cast("int")).alias("date_year_differs_from_program_year"),
               F.min("d").alias("min_date"), F.max("d").alias("max_date"), F.countDistinct("maker_id").alias("distinct_makers_year")).first().asDict()
    q["program_year"] = y; qual.append(q)
    print("STEP", y, "months", len(m), "rows", int(m.rows.sum()), "seconds", round(time.time() - t0, 1), flush=True)
pd.concat(mon).to_csv(o1, index=False); pd.DataFrame(qual).to_csv(o2, index=False)
print("DONE", round(time.time() - t0, 1), flush=True)
