"""Open Payments general payments: one program year -> interim Parquet + summary tables.

Pipeline per year (never overwrites existing outputs; skips steps whose output exists):
  1. download CSV (resumable curl; refuses if free disk after download would be under 15 GB)
  2. convert to Parquet with only the needed columns (no names, no street addresses), counting rows
     with Spark's Observation during the write; Contextual_Information is kept only as its length plus
     a redacted random sample (capitalized words and digits masked) for the text check
  3. summary tables from the Parquet (fast, multi-threaded)
  4. class-NPI-filtered Parquet for the joins
"""
from __future__ import annotations

import csv
import io
import re
import shutil
import subprocess
import time
import urllib.request
from pathlib import Path

import pandas as pd

from . import classes, config

URL = ("https://download.cms.gov/openpayments/PGYR{y}_P06302026_06032026/"
       "OP_DTL_GNRL_PGYR{y}_P06302026_06032026.csv")
MIN_FREE_GB = 15
FIXED = {
    "Covered_Recipient_Type": "recipient_type",
    "Covered_Recipient_Profile_ID": "profile_id",
    "Covered_Recipient_NPI": "npi",
    "Covered_Recipient_Specialty_1": "specialty",
    "Recipient_State": "state",
    "Applicable_Manufacturer_or_Applicable_GPO_Making_Payment_ID": "maker_id",
    "Applicable_Manufacturer_or_Applicable_GPO_Making_Payment_Name": "maker_name",
    "Total_Amount_of_Payment_USDollars": "amount",
    "Date_of_Payment": "pay_date",
    "Number_of_Payments_Included_in_Total_Amount": "n_payments",
    "Form_of_Payment_or_Transfer_of_Value": "form",
    "Nature_of_Payment_or_Transfer_of_Value": "nature",
    "Record_ID": "record_id",
    "Program_Year": "program_year",
}


def dirs(year: int) -> dict[str, Path]:
    root = Path(config.base())
    return {
        "csv": Path(config.op_csv_dir_override(year) or root / "raw" / f"op_general_{year}"),
        "full": root / "data/interim" / f"op_{year}" / "full.parquet",
        "cls": root / "data/interim" / f"op_class_{year}.parquet",
        "tables": root / "outputs/tables",
    }


def log_runtime(year: int, step: str, seconds: float, nbytes: int | None = None, note: str = ""):
    p = Path(config.base()) / "outputs/tables/op_runtime.csv"
    new = not p.exists()
    with open(p, "a", newline="") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(["year", "step", "seconds", "bytes", "note"])
        w.writerow([year, step, round(seconds, 1), nbytes, note])


def remote_size(url: str) -> int:
    req = urllib.request.Request(url, headers={"Range": "bytes=0-0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return int(r.headers["Content-Range"].split("/")[1])


def download(year: int) -> Path:
    d = dirs(year)["csv"]
    d.mkdir(parents=True, exist_ok=True)
    url = URL.format(y=year)
    dest = d / url.rsplit("/", 1)[1]
    size = remote_size(url)
    if dest.exists() and dest.stat().st_size == size:
        return dest
    free = shutil.disk_usage(d).free
    if free - size < MIN_FREE_GB * 1024**3:
        raise RuntimeError(f"{year}: free disk {free/1e9:.1f} GB minus {size/1e9:.1f} GB would "
                           f"fall under {MIN_FREE_GB} GB; not downloading")
    t0 = time.time()
    subprocess.run(["curl", "-sS", "-L", "-C", "-", "-o", str(dest), url], check=True)
    if dest.stat().st_size != size:
        raise RuntimeError(f"{year}: downloaded {dest.stat().st_size} bytes, expected {size}")
    log_runtime(year, "download", time.time() - t0, size)
    return dest


def _pick(cols: list[str], pattern: str, n: int = 5) -> dict[int, str]:
    """Find columns like <something>_1.._5 matching a regex; returns {i: column}."""
    out = {}
    for c in cols:
        m = re.match(pattern, c)
        if m:
            out[int(m.group(1))] = c
    return {i: out[i] for i in sorted(out) if 1 <= i <= n}


def header(csv_path: Path) -> list[str]:
    with open(csv_path, "rb") as fh:
        first = fh.read(20000).decode("utf-8", "replace").split("\n")[0]
    return next(csv.reader(io.StringIO(first)))


def convert(year: int, spark) -> dict:
    from pyspark.sql import Observation, functions as F

    d = dirs(year)
    if d["full"].exists():
        return {"skipped": True}
    csv_path = next(d["csv"].glob("*.csv"))
    cols = header(csv_path)
    names = _pick(cols, r"^Name_of_(?:Associated_Covered_)?Drug_or_Biological(?:_or_Device_or_Medical_Supply_)?(\d)$")
    ndcs = _pick(cols, r"^(?:Associated_Drug_or_Biological_NDC_|NDC_of_Associated_Covered_Drug_or_Biological)(\d)$")
    inds = _pick(cols, r"^Indicate_Drug_or_Biological_or_Device_or_Medical_Supply_(\d)$")
    # Column resolution. PY2013-2015 files use older names; only these renames are applied (explicit, logged). A KEY column that is
    # absent under both names stops the run (never guessed); other absent columns are filled with nulls and reported.
    ALIAS = {"Covered_Recipient_Profile_ID": ["Physician_Profile_ID"], "Covered_Recipient_NPI": ["Physician_NPI"],
             "Covered_Recipient_Specialty_1": ["Physician_Specialty"]}
    KEY = {"Covered_Recipient_NPI", "Applicable_Manufacturer_or_Applicable_GPO_Making_Payment_Name", "Total_Amount_of_Payment_USDollars",
           "Date_of_Payment", "Nature_of_Payment_or_Transfer_of_Value"}
    resolved, renamed, null_filled = {}, {}, []
    for c in FIXED:
        if c in cols:
            resolved[c] = c
            continue
        alt = [x for x in ALIAS.get(c, []) if x in cols]
        if alt:
            resolved[c], renamed[c] = alt[0], alt[0]
        elif c in KEY:
            raise RuntimeError(f"{year}: KEY column missing under every known name: {c}")
        else:
            resolved[c] = None
            null_filled.append(c)
    print("COLUMN_MAP", year, "renamed (2019+ name <- file name):", renamed, "| null-filled:", null_filled,
          "| drug-name cols", len(names), "ndc cols", len(ndcs), "indicator cols", len(inds), "| Contextual_Information present:", "Contextual_Information" in cols, flush=True)
    t0 = time.time()
    df = (spark.read.option("header", True).option("multiLine", True)
          .option("escape", '"').option("quote", '"').csv(str(csv_path)))
    nul = lambda: F.lit(None).cast("string")
    sel = [(F.col(resolved[c]) if resolved[c] else nul()).alias(a_) for c, a_ in FIXED.items()]
    sel[[a_ for a_ in FIXED.values()].index("amount")] = F.col(resolved["Total_Amount_of_Payment_USDollars"]).cast("double").alias("amount")
    for i in range(1, 6):
        sel.append((F.col(names[i]) if i in names else nul()).alias(f"name_{i}"))
    for i in range(1, 6):
        sel.append((F.col(ndcs[i]) if i in ndcs else nul()).alias(f"ndc_{i}"))
    for i in range(1, 6):
        sel.append((F.col(inds[i]) if i in inds else nul()).alias(f"indicator_{i}"))
    ctx = F.trim(F.col("Contextual_Information")) if "Contextual_Information" in cols else F.lit(None).cast("string")
    redacted = F.regexp_replace(F.regexp_replace(ctx, r"[A-Z][A-Za-z'\-\.]*", "[X]"), r"[0-9]", "#")
    sel.append(F.coalesce(F.length(ctx), F.lit(0)).alias("contextual_len"))
    sel.append(F.when((F.rand(42) < 0.0005) & (F.length(ctx) > 0), redacted).alias("contextual_redacted_sample"))
    out = df.select(*sel)
    obs = Observation("rows")
    d["full"].parent.mkdir(parents=True, exist_ok=True)
    out.observe(obs, F.count(F.lit(1)).alias("n")).write.option("compression", "snappy").parquet(str(d["full"]))
    n_csv = obs.get["n"]
    n_pq = spark.read.parquet(str(d["full"])).count()
    sec = time.time() - t0
    log_runtime(year, "csv_to_parquet", sec, csv_path.stat().st_size, f"rows={n_pq}")
    if n_csv != n_pq:
        raise RuntimeError(f"{year}: row count mismatch csv={n_csv} parquet={n_pq}")
    return {"rows": n_pq, "seconds": sec, "name_cols": len(names), "ndc_cols": len(ndcs), "renamed": renamed, "null_filled": null_filled}


def redact(text: str) -> str:
    """Display redaction: Spark already masked capitalized words and digits; also mask emails."""
    return re.sub(r"\S+@\S+", "[EMAIL]", text)


def summarize(year: int, spark) -> dict:
    from pyspark.sql import functions as F

    d = dirs(year)
    t = d["tables"]
    t.mkdir(parents=True, exist_ok=True)
    df = spark.read.parquet(str(d["full"]))
    n = df.count()
    s = df.agg(
        F.countDistinct("npi").alias("distinct_npis"),
        F.countDistinct("profile_id").alias("distinct_profile_ids"),
        F.sum("amount").alias("total_usd"), F.mean("amount").alias("mean_usd"),
        F.sum((F.col("amount") < 0).cast("int")).alias("negative_rows"),
        F.sum(F.col("npi").isNull().cast("int")).alias("null_npi_rows"),
        F.sum((F.col("recipient_type") == "Covered Recipient Teaching Hospital").cast("int")).alias("teaching_hospital_rows"),
    ).first().asDict()
    q = df.approxQuantile("amount", [0.5, 0.9, 0.99], 0.001)
    s.update(year=year, rows=n, median_usd=q[0], p90_usd=q[1], p99_usd=q[2],
             max_usd=df.agg(F.max("amount")).first()[0])
    pd.DataFrame([s]).to_csv(t / f"op_{year}_summary.csv", index=False)
    (df.groupBy("nature").agg(F.count("*").alias("rows"), F.sum("amount").alias("usd"),
                              F.countDistinct("npi").alias("distinct_npis"))
       .orderBy(F.desc("usd")).toPandas().to_csv(t / f"op_{year}_by_nature.csv", index=False))
    (df.groupBy("maker_id", "maker_name").agg(F.count("*").alias("rows"), F.sum("amount").alias("usd"),
                                               F.countDistinct("npi").alias("distinct_npis"))
       .orderBy(F.desc("usd")).toPandas().to_csv(t / f"op_{year}_manufacturers_all.csv", index=False))
    pd.read_csv(t / f"op_{year}_manufacturers_all.csv").head(15).to_csv(t / f"op_{year}_top15_manufacturers.csv", index=False)
    # log10 histogram of positive amounts (bins of 0.25 in log10)
    (df.filter(F.col("amount") > 0).withColumn("bin", F.floor(F.log10("amount") * 4) / 4)
       .groupBy("bin").count().orderBy("bin").toPandas().to_csv(t / f"op_{year}_amount_hist_log10.csv", index=False))
    # Contextual_Information
    c = df.agg(F.mean((F.col("contextual_len") > 0).cast("double")).alias("share_nonblank"),
               F.sum((F.col("contextual_len") > 0).cast("int")).alias("rows_nonblank")).first().asDict()
    nb = df.filter(F.col("contextual_len") > 0)
    lq = nb.approxQuantile("contextual_len", [0.1, 0.25, 0.5, 0.75, 0.9, 0.99], 0.001) if c["rows_nonblank"] else [None] * 6
    c.update(year=year, rows=n, len_p10=lq[0], len_p25=lq[1], len_median=lq[2], len_p75=lq[3], len_p90=lq[4], len_p99=lq[5],
             mean_len_nonblank=nb.agg(F.mean("contextual_len")).first()[0])
    pd.DataFrame([c]).to_csv(t / f"op_{year}_contextual.csv", index=False)
    ex = df.filter(F.col("contextual_redacted_sample").isNotNull()).select("contextual_redacted_sample").limit(2000).toPandas()
    ex = ex.sample(min(10, len(ex)), random_state=1).contextual_redacted_sample.map(redact).tolist() if len(ex) else []
    (t / f"op_{year}_contextual_examples.txt").write_text("\n".join(f"{i+1}. {e}" for i, e in enumerate(ex)))
    # rows naming a class brand or generic, by manufacturer (source for the manufacturer lookup)
    bl = classes.brand_lookup()
    generics = ["infliximab", "trastuzumab", "bevacizumab", "rituximab", "filgrastim", "pegfilgrastim"]
    pat = r"(?i)\b(" + "|".join(sorted(set(bl.brand_lc) | set(generics))) + r")"
    ncols = [c_ for c_ in df.columns if c_.startswith("name_")]
    nm = F.concat_ws(" | ", *[F.coalesce(F.col(c_), F.lit("")) for c_ in ncols])
    named = df.withColumn("all_names", nm).filter(F.length(F.trim("all_names")) > 0)
    hit = named.filter(F.col("all_names").rlike(pat))
    cn = {"year": year, "rows_naming_any_product": named.count(), "rows_naming_class_drug": hit.count(),
          "usd_naming_class_drug": hit.agg(F.sum("amount")).first()[0]}
    pd.DataFrame([cn]).to_csv(t / f"op_{year}_class_drug_naming.csv", index=False)
    (hit.withColumn("matched", F.lower(F.regexp_extract("all_names", pat, 1)))
        .groupBy("maker_id", "maker_name", "matched").agg(F.count("*").alias("rows"), F.sum("amount").alias("usd"))
        .orderBy(F.desc("rows")).toPandas().to_csv(t / f"op_{year}_class_named_by_maker.csv", index=False))
    return {**s, **c, **cn}


def class_filter(year: int, spark) -> int:
    from pyspark.sql import functions as F

    d = dirs(year)
    if d["cls"].exists():
        return -1
    npis = spark.read.parquet(str(Path(config.base()) / "data/interim/class_npis.parquet")).select(F.col("npi").alias("class_npi"))
    df = spark.read.parquet(str(d["full"])).drop("contextual_redacted_sample")
    out = df.join(F.broadcast(npis), df.npi == npis.class_npi).drop("class_npi")
    out.write.option("compression", "snappy").parquet(str(d["cls"]))
    return spark.read.parquet(str(d["cls"])).count()


def process_year(year: int, spark, keep_csv: bool = True) -> dict:
    t0 = time.time()
    res = {"year": year}
    if not list(dirs(year)["csv"].glob("*.csv")):   # download only when no CSV is on disk (2013-2018 CSVs are extracted from the zips by hand)
        download(year)
    res["convert"] = convert(year, spark)
    res["summary"] = summarize(year, spark)
    res["class_rows"] = class_filter(year, spark)
    if not keep_csv and dirs(year)["full"].exists():
        for f in dirs(year)["csv"].glob("*.csv"):
            f.unlink()
    res["total_seconds"] = round(time.time() - t0, 1)
    return res
