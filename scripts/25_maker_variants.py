"""Open Payments 2022-2024: rows, rows with an NPI, distinct recipients and dollars per payer (maker_id, maker_name) for Amgen, Genentech/IDEC, Pfizer/Hospira, Janssen,
Celltrion, Accord, Lupin and every maker in lookup_manufacturers_20261120_pb, from the FULL Parquet files (all recipients, not only class doctors), plus file-wide totals
(rows, share of rows without an NPI). Aggregates only (company names, no recipients). Read-only; one Spark job; writes a NEW CSV.
Usage: python scripts/25_maker_variants.py <project_root> <date>   (env: . ./env.sh; launch detached)"""
import re, sys
from pathlib import Path
import pandas as pd
from pyspark.sql import functions as F
from opan.spark import get_spark

root, date = Path(sys.argv[1]).resolve(), sys.argv[2]
out = root / f"outputs/tables/maker_variants_check_{date}.csv"; out2 = root / f"outputs/tables/op_filewide_npi_check_{date}.csv"
for p in (out, out2):
    if p.exists():
        sys.exit(f"{p} exists; refusing to overwrite")
lk = pd.read_parquet(root / "data/analysis/lookup_manufacturers_20261120_pb")
ids = sorted(set(lk.maker_id.astype(str)))
PAT = r"(amgen|genentech|idec|pfizer|hospira|janssen|celltrion|accord|lupin)"
spark = get_spark("maker_variants")
rows, tot = [], []
for y in (2022, 2023, 2024):
    d = spark.read.parquet(str(root / f"data/interim/op_{y}/full.parquet")).select("maker_id", "maker_name", "npi", "amount")
    d = d.withColumn("maker_id", F.col("maker_id").cast("string"))
    t = d.agg(F.count("*").alias("rows"), F.sum(F.col("npi").isNull().cast("int")).alias("rows_null_npi"), F.countDistinct("npi").alias("distinct_npis"), F.sum("amount").alias("usd")).collect()[0]
    tot.append({"year": y, "rows": t["rows"], "rows_null_npi": t["rows_null_npi"], "share_null_npi": t["rows_null_npi"] / t["rows"], "distinct_npis": t["distinct_npis"], "total_usd": t["usd"]})
    s = d.filter(F.lower("maker_name").rlike(PAT) | F.col("maker_id").isin(ids))
    g = (s.groupBy("maker_id", "maker_name").agg(F.count("*").alias("rows"), F.sum(F.col("npi").isNull().cast("int")).alias("rows_null_npi"),
                                                  F.countDistinct("npi").alias("distinct_recipients"), F.sum("amount").alias("usd")).toPandas())
    g["year"] = y; rows.append(g)
r = pd.concat(rows, ignore_index=True)
r["in_lookup_by_id"] = r.maker_id.isin(ids)
r["family_hit"] = r.maker_name.str.lower().str.extract(PAT)[0]
r["lookup_roles"] = r.maker_id.map(lk.groupby(lk.maker_id.astype(str)).apply(lambda x: "; ".join(f"{a}:{b}" for a, b in zip(x.drug_class, x.role))))
r.sort_values(["family_hit", "maker_name", "year"]).to_csv(out, index=False)
pd.DataFrame(tot).to_csv(out2, index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 300); pd.set_option("display.max_colwidth", 55)
print(pd.DataFrame(tot).to_string(index=False))
fam = r[r.family_hit.notna()].sort_values(["family_hit", "maker_name", "year"])
print(fam[["family_hit", "maker_id", "maker_name", "year", "rows", "rows_null_npi", "distinct_recipients", "usd", "in_lookup_by_id"]].round(0).to_string(index=False))
print("\nfamily-pattern makers NOT in lookup by id:"); print(fam[~fam.in_lookup_by_id][["maker_id", "maker_name", "year", "rows", "usd"]].round(0).to_string(index=False))
