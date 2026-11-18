"""Part B by Provider and Service: full-file quality profile for one year (Spark), then CSV deleted.

The class-code pulls (raw/partb_api) cannot show file-wide quality (vaccine/organization shares, key
uniqueness, missing values, small-cell threshold), so this downloads each yearly CSV, profiles it, and removes
the CSV. Outputs: outputs/tables/partb_quality_<year>*.csv.  Never overwrites; skips if outputs exist.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import time
import urllib.request
from pathlib import Path

import pandas as pd

from . import config
from .openpayments import log_runtime, MIN_FREE_GB

BENE_VALUES = list(range(1, 41))


def catalog_urls() -> dict[int, str]:
    """Yearly CSV URL per data year from the saved data.cms.gov catalog."""
    cat = json.load(open(Path(config.base()) / "raw/catalog/data.json"))
    out = {}
    for ds in cat["dataset"]:
        t = ds.get("title", "")
        if t.startswith("Medicare Physician & Other Practitioners - by Provider and Service"):
            year = int(t.split(":")[1].strip()[:4])
            for dist in ds.get("distribution", []):
                if dist.get("format") == "CSV":
                    out[year] = dist["downloadURL"] if "downloadURL" in dist else dist["accessURL"]
    return out


def remote_size(url: str) -> int:
    req = urllib.request.Request(url, headers={"Range": "bytes=0-0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return int(r.headers["Content-Range"].split("/")[1])


def download(year: int, url: str) -> Path:
    d = Path(config.base()) / "raw" / f"partb_full_{year}"
    d.mkdir(parents=True, exist_ok=True)
    dest = d / url.rsplit("/", 1)[1]
    size = remote_size(url)
    if dest.exists() and dest.stat().st_size == size:
        return dest
    free = shutil.disk_usage(d).free
    if free - size < MIN_FREE_GB * 1024**3:
        raise RuntimeError(f"{year}: not enough free disk for {size/1e9:.1f} GB (free {free/1e9:.1f} GB)")
    t0 = time.time()
    subprocess.run(["curl", "-sS", "-L", "-C", "-", "-o", str(dest), url], check=True)
    if dest.stat().st_size != size:
        raise RuntimeError(f"{year}: size mismatch {dest.stat().st_size} vs {size}")
    log_runtime(year, "partb_download", time.time() - t0, size)
    return dest


def profile_year(year: int, spark, csv_path: Path) -> dict:
    from pyspark.sql import functions as F

    t = Path(config.base()) / "outputs/tables"
    t0 = time.time()
    df = spark.read.option("header", True).csv(str(csv_path))
    cols = df.columns
    df = (df.withColumn("benes", F.col("Tot_Benes").cast("double"))
            .withColumn("srvcs", F.col("Tot_Srvcs").cast("double"))
            .withColumn("allowed", F.col("Avg_Mdcr_Alowd_Amt").cast("double"))
            .withColumn("vaccine", F.col("HCPCS_Cd").rlike("^9[01]"))
            .withColumn("is_org", F.col("Rndrng_Prvdr_Ent_Cd") == "O")
            .withColumn("is_drug", F.col("HCPCS_Drug_Ind") == "Y")).cache()
    n = df.count()
    a = df.agg(
        F.sum(F.col("is_drug").cast("int")).alias("drug_rows"),
        F.sum(F.col("vaccine").cast("int")).alias("vaccine_rows"),
        F.sum((F.col("vaccine") & F.col("is_drug")).cast("int")).alias("vaccine_drug_rows"),
        F.sum(F.col("is_org").cast("int")).alias("org_rows"),
        F.sum((F.col("is_org") & F.col("is_drug")).cast("int")).alias("org_drug_rows"),
        F.countDistinct("Rndrng_NPI").alias("distinct_npis"),
    ).first().asDict()
    dup = (df.groupBy("Rndrng_NPI", "HCPCS_Cd", "Place_Of_Srvc").count().filter("count > 1").count())
    row = {"year": year, "rows": n, "columns": len(cols), **a,
           "share_vaccine_of_rows": a["vaccine_rows"] / n, "share_vaccine_of_drug_rows": a["vaccine_drug_rows"] / max(a["drug_rows"], 1),
           "share_org_of_rows": a["org_rows"] / n, "share_org_of_drug_rows": a["org_drug_rows"] / max(a["drug_rows"], 1),
           "duplicate_key_groups_NPI_HCPCS_POS": dup}
    pd.DataFrame([row]).to_csv(t / f"partb_quality_{year}.csv", index=False)
    miss = df.select([F.sum((F.col(f"`{c}`").isNull() | (F.trim(F.col(f"`{c}`")) == "")).cast("int")).alias(c) for c in cols]).first().asDict()
    pd.DataFrame({"column": list(miss), "missing_rows": list(miss.values()),
                  "missing_share": [v / n for v in miss.values()]}).to_csv(t / f"partb_quality_{year}_missing.csv", index=False)
    # Tot_Benes: small-cell suppression threshold check
    q = df.approxQuantile("benes", [0.0, 0.01, 0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 0.99, 1.0], 0.0005)
    hist = (df.filter(F.col("benes") <= max(BENE_VALUES)).groupBy("benes").count().orderBy("benes").toPandas())
    hist["share_of_rows"] = hist["count"] / n
    hist.to_csv(t / f"partb_quality_{year}_benes_hist.csv", index=False)
    pd.DataFrame([{"year": year, "min": q[0], "p1": q[1], "p5": q[2], "p10": q[3], "p25": q[4], "median": q[5],
                   "p75": q[6], "p90": q[7], "p99": q[8], "max": q[9],
                   "share_rows_below_11": float(hist.loc[hist.benes < 11, "count"].sum()) / n,
                   "share_rows_at_11": float(hist.loc[hist.benes == 11, "count"].sum()) / n,
                   "share_rows_at_12_to_15": float(hist.loc[(hist.benes >= 12) & (hist.benes <= 15), "count"].sum()) / n}]
                 ).to_csv(t / f"partb_quality_{year}_benes_summary.csv", index=False)
    df.unpersist()
    sec = time.time() - t0
    log_runtime(year, "partb_profile", sec, csv_path.stat().st_size, f"rows={n}")
    return {**row, "seconds": round(sec, 1)}


def process_year(year: int, spark, delete_csv: bool = True) -> dict:
    t = Path(config.base()) / "outputs/tables"
    if (t / f"partb_quality_{year}_benes_summary.csv").exists():
        return {"year": year, "skipped": True}
    url = catalog_urls()[year]
    csv = download(year, url)
    res = profile_year(year, spark, csv)
    if delete_csv:
        csv.unlink()
    return res
