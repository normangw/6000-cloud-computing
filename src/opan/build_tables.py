"""Build the analysis-ready Parquet tables (data/analysis/). Run via scripts/04_build_tables.py.

Inputs (existing, not re-downloaded): raw/partb_api/partb_class_<year>.parquet (class codes, 2013-2024),
outputs/asp_all.parquet (9 ASP quarters), data/interim/op_class_<year>.parquet (Open Payments rows for class NPIs),
outputs/tables/op_<year>_class_named_by_maker.csv (manufacturer evidence).
Descriptive only: no estimates. No names/addresses are written; NPI is kept only as a join key.
"""
from __future__ import annotations

import glob
import json
from pathlib import Path

import pandas as pd
from pyspark.sql import DataFrame, Window, functions as F

from . import classes, config

LOW_CONF = "pegfilgrastim"
TREATED_SHARE = 0.75          # "flagged 8% in the large majority of quarters" = at least 75% of the quarters present
MIN_EVIDENCE_ROWS = 5         # payment rows naming a brand needed to call a maker a brand's maker
ASP_QUARTERS = ["2022Q4", "2023Q1", "2023Q2", "2023Q3", "2023Q4", "2024Q1", "2024Q2", "2024Q3", "2024Q4"]
YEAR_QUARTERS = {2022: ["2022Q4"], 2023: ASP_QUARTERS[1:5], 2024: ASP_QUARTERS[5:]}


OUT_ROOT: str | None = None   # override for trial runs (e.g. data/interim/trial_analysis); None = data/analysis


def out_dir(name: str) -> str:
    if OUT_ROOT:
        return f"{OUT_ROOT}/{name}"
    return config.path("analysis", name)


def analysis_root() -> Path:
    return Path(OUT_ROOT) if OUT_ROOT else Path(config.base()) / "data/analysis"


def write(df: DataFrame, name: str, partition: str | None = None) -> None:
    w = df.write.mode("overwrite").option("compression", "snappy")
    if partition:
        w = w.partitionBy(partition)
    w.parquet(out_dir(name))
    schema_dir = analysis_root() / "schemas"
    schema_dir.mkdir(parents=True, exist_ok=True)
    (schema_dir / f"{name}.json").write_text(json.dumps(json.loads(df.schema.json()), indent=2))


# ---------------------------------------------------------------- lookups
def lookup_class_codes(spark) -> DataFrame:
    lk = classes.lookup()[["hcpcs", "drug_class", "product_type", "brand_name", "unit_multiplier", "is_legacy",
                           "billing_unit", "low_confidence_prices"]]
    return spark.createDataFrame(lk)


def manufacturer_evidence() -> pd.DataFrame:
    """Rows/dollars of Open Payments payments naming each class brand, by paying manufacturer (all years loaded)."""
    frames = []
    for f in sorted(glob.glob(str(Path(config.base()) / "outputs/tables/op_20*_class_named_by_maker.csv"))):
        d = pd.read_csv(f, dtype={"maker_id": str})
        d["year"] = int(Path(f).name.split("_")[1])
        frames.append(d)
    if not frames:
        return pd.DataFrame(columns=["maker_id", "maker_name", "matched", "rows", "usd", "year"])
    return pd.concat(frames, ignore_index=True)


def manufacturer_lookup() -> pd.DataFrame:
    """maker_id x drug_class -> role. Built from brand-naming payment rows (Purple Book not obtained)."""
    ev = manufacturer_evidence()
    bl = classes.brand_lookup().drop_duplicates("brand_lc")
    ev = ev.merge(bl[["brand_lc", "drug_class", "product_type", "brand_name"]], left_on="matched", right_on="brand_lc")
    if ev.empty:
        return pd.DataFrame(columns=["maker_id", "maker_name", "drug_class", "role", "evidence_rows",
                                     "evidence_usd", "evidence_brands", "years_seen", "source"])
    g = (ev.groupby(["maker_id", "drug_class", "product_type"])
           .agg(maker_name=("maker_name", lambda s: s.value_counts().index[0]), rows=("rows", "sum"), usd=("usd", "sum"),
                brands=("brand_name", lambda s: ", ".join(sorted(set(s)))), years=("year", lambda s: ",".join(map(str, sorted(set(s))))))
           .reset_index())
    g = g[g.rows >= MIN_EVIDENCE_ROWS]
    out = []
    for (mid, cls), s in g.groupby(["maker_id", "drug_class"]):
        types = set(s.product_type)
        role = "both" if len(types) == 2 else ("originator_maker" if "originator" in types else "biosimilar_maker")
        out.append({"maker_id": mid, "maker_name": s.maker_name.iloc[0], "drug_class": cls, "role": role,
                    "evidence_rows": int(s.rows.sum()), "evidence_usd": float(s.usd.sum()),
                    "evidence_brands": "; ".join(sorted(set(", ".join(s.brands).split(", ")))),
                    "years_seen": ",".join(sorted(set(",".join(s.years).split(",")))),
                    "source": "open_payments_brand_naming_rows"})
    return pd.DataFrame(out)


# ---------------------------------------------------------------- ASP
def asp_quarterly(spark) -> DataFrame:
    a = pd.read_parquet(Path(config.base()) / "outputs/asp_all.parquet")
    a = a.rename(columns={"flag_amp": "flag_amp_based", "flag_lesser": "flag_lesser_of"})
    lk = classes.lookup()[["hcpcs", "drug_class", "product_type"]]
    a = a.merge(lk, on="hcpcs", how="left")
    a["spread_per_unit"] = a.payment_limit * 6 / 106
    a.loc[a.flag_amp_based, "spread_per_unit"] = None      # AMP-based limits are not ASP+6%: excluded from price analysis
    cols = ["hcpcs", "quarter", "payment_limit", "dosage", "notes_raw", "flag_8pct", "flag_amp_based",
            "flag_lesser_of", "spread_per_unit", "drug_class", "product_type"]
    return spark.createDataFrame(a[cols].astype({"payment_limit": "float64", "spread_per_unit": "float64"}))


# ---------------------------------------------------------------- Part B class panel
def partb_class(spark) -> DataFrame:
    pb = spark.read.parquet(config.path("partb_class", "partb_class_20*.parquet"))
    pb = pb.filter(F.col("Rndrng_Prvdr_Ent_Cd") == "I").filter(~F.col("HCPCS_Cd").rlike("^9[01]"))
    lk = lookup_class_codes(spark)
    d = pb.join(F.broadcast(lk), pb.HCPCS_Cd == lk.hcpcs)
    return (d.withColumn("units_original", F.col("Tot_Srvcs"))
             .withColumn("units", F.col("Tot_Srvcs") * F.col("unit_multiplier"))
             .withColumn("spend", F.col("Tot_Srvcs") * F.col("Avg_Mdcr_Alowd_Amt")))


def product_year(spark, pb: DataFrame, asp: DataFrame) -> DataFrame:
    base = (pb.groupBy("hcpcs", "drug_class", "product_type", "year")
              .agg(F.countDistinct("Rndrng_NPI").alias("doctors"), F.sum("units_original").alias("units_original"),
                   F.sum("units").alias("units"), F.sum("spend").alias("spend_estimate")))
    first = (base.filter(F.col("units") > 0).groupBy("hcpcs").agg(F.min("year").alias("first_year_nonzero_units")))
    # ASP quarter -> data year
    q = asp.filter(F.col("drug_class").isNotNull()).withColumn("year", F.substring("quarter", 1, 4).cast("int"))
    qs = (q.groupBy("hcpcs", "year").agg(
        F.count("*").alias("n_quarters"),
        F.mean(F.col("flag_8pct").cast("double")).alias("share_of_quarters_flag_8pct"),
        F.mean(F.col("flag_amp_based").cast("double")).alias("share_of_quarters_amp_based"),
        F.mean(F.when(~F.col("flag_amp_based"), F.col("payment_limit"))).alias("mean_payment_limit_per_unit")))
    out = base.join(first, "hcpcs", "left").join(qs.drop("n_quarters"), ["hcpcs", "year"], "left")
    # whole-window flag share (9 quarters) -> Design 2 treatment
    win = (q.groupBy("hcpcs").agg(F.count("*").alias("q_present"), F.sum(F.col("flag_8pct").cast("int")).alias("q_flag8")))
    out = out.join(win, "hcpcs", "left")
    out = (out.withColumn("preexisting_before_oct2022",
                          (F.col("product_type") == "biosimilar") & (F.col("first_year_nonzero_units") <= 2021))
              .withColumn("low_confidence", F.col("drug_class") == LOW_CONF))
    treated = ((F.col("product_type") == "biosimilar") & (F.col("q_flag8") / F.col("q_present") >= TREATED_SHARE)
               & (F.col("drug_class") != LOW_CONF))
    out = out.withColumn("design2_treated", F.when(F.col("product_type") != "biosimilar", F.lit(None).cast("boolean"))
                         .when(F.col("drug_class") == LOW_CONF, F.lit(None).cast("boolean")).otherwise(treated))
    # Design 2 intensity: 0.02 x (originator limit in 2022Q4 / 1.06) per billing unit; pegfilgrastim excluded
    orig_lim = (q.filter((F.col("product_type") == "originator") & (F.col("quarter") == "2022Q4"))
                  .select("drug_class", (0.02 * F.col("payment_limit") / 1.06).alias("design2_intensity")))
    out = out.join(orig_lim, "drug_class", "left")
    out = out.withColumn("design2_intensity", F.when(F.col("drug_class") == LOW_CONF, F.lit(None).cast("double"))
                         .otherwise(F.col("design2_intensity")))
    # ranking price per converted billing unit: ASP limit where available (not low-confidence), else Part B allowed amount
    partb_price = F.col("spend_estimate") / F.col("units")
    out = out.withColumn("price_basis", F.when(F.col("mean_payment_limit_per_unit").isNotNull() & ~F.col("low_confidence"), "asp_limit")
                         .otherwise("partb_allowed"))
    out = out.withColumn("ranking_price_per_unit", F.when(F.col("price_basis") == "asp_limit", F.col("mean_payment_limit_per_unit"))
                         .otherwise(partb_price))
    cols = ["hcpcs", "drug_class", "product_type", "year", "doctors", "units_original", "units", "spend_estimate",
            "mean_payment_limit_per_unit", "share_of_quarters_flag_8pct", "share_of_quarters_amp_based",
            "first_year_nonzero_units", "preexisting_before_oct2022", "design2_treated", "design2_intensity",
            "low_confidence", "price_basis", "ranking_price_per_unit"]
    return out.select(*cols)


# ---------------------------------------------------------------- payments
def op_class_rows(spark) -> DataFrame | None:
    files = sorted(glob.glob(str(Path(config.base()) / "data/interim/op_class_20*.parquet")))
    if not files:
        return None
    df = spark.read.parquet(*files)
    return df.withColumn("pay_year", F.col("program_year").cast("int"))


def payments_tables(spark, roles: pd.DataFrame):
    """Returns (payments_doctor_year, payments_doctor_class_year) or (None, None) if no Open Payments data."""
    op = op_class_rows(spark)
    if op is None:
        return None, None
    op = op.filter(F.col("npi").isNotNull())
    rl = spark.createDataFrame(roles[["maker_id", "drug_class", "role"]]) if len(roles) else None
    # any-class role per maker for the npi x year table
    any_role = (spark.createDataFrame(
        roles.groupby("maker_id").role.agg(lambda s: "both" if len(set(s)) > 1 or "both" in set(s) else s.iloc[0]).reset_index(name="any_role")
        ) if len(roles) else None)
    o = op.join(any_role, "maker_id", "left") if any_role is not None else op.withColumn("any_role", F.lit(None).cast("string"))
    nature = (o.groupBy("npi", "pay_year", "nature").agg(F.sum("amount").alias("u"))
                .withColumn("r", F.row_number().over(Window.partitionBy("npi", "pay_year").orderBy(F.desc("u"))))
                .filter("r = 1").select("npi", "pay_year", F.col("nature").alias("top_nature_of_payment")))
    pdy = (o.groupBy("npi", "pay_year").agg(
        F.sum("amount").alias("total_payments"), F.sum(F.col("n_payments").cast("double")).alias("n_payments"),
        F.sum(F.when(F.col("any_role") == "originator_maker", F.col("amount"))).alias("payments_from_originator_maker"),
        F.sum(F.when(F.col("any_role") == "biosimilar_maker", F.col("amount"))).alias("payments_from_biosimilar_makers"),
        F.sum(F.when(F.col("any_role") == "both", F.col("amount"))).alias("payments_from_both_role_makers"),
        F.sum(F.when(F.col("any_role").isNull(), F.col("amount"))).alias("payments_other"),
    ).join(nature, ["npi", "pay_year"], "left").withColumnRenamed("pay_year", "year").fillna(0, subset=[
        "payments_from_originator_maker", "payments_from_biosimilar_makers", "payments_from_both_role_makers", "payments_other"]))
    # class-specific version: role of the maker within the class
    classes_df = spark.createDataFrame(pd.DataFrame({"drug_class": list(classes.lookup().drug_class.unique())}))
    oc = o.crossJoin(classes_df)
    if rl is not None:
        oc = oc.join(rl, ["maker_id", "drug_class"], "left")
    else:
        oc = oc.withColumn("role", F.lit(None).cast("string"))
    pdc = (oc.groupBy("npi", "pay_year", "drug_class").agg(
        F.sum("amount").alias("total_payments"),
        F.sum(F.when(F.col("role") == "originator_maker", F.col("amount"))).alias("payments_from_originator_maker"),
        F.sum(F.when(F.col("role") == "biosimilar_maker", F.col("amount"))).alias("payments_from_biosimilar_makers"),
        F.sum(F.when(F.col("role") == "both", F.col("amount"))).alias("payments_from_both_role_makers"),
        F.sum(F.when(F.col("role").isNull(), F.col("amount"))).alias("payments_other"))
        .withColumnRenamed("pay_year", "year")
        .fillna(0, subset=["payments_from_originator_maker", "payments_from_biosimilar_makers",
                           "payments_from_both_role_makers", "payments_other"]))
    return pdy, pdc


# ---------------------------------------------------------------- doctor-class-year
def doctor_class_year(spark, pb: DataFrame, prod: DataFrame, pdc: DataFrame | None) -> DataFrame:
    # highest-priced product per class-year among products with units
    w = Window.partitionBy("drug_class", "year").orderBy(F.desc("ranking_price_per_unit"))
    top = (prod.filter(F.col("units") > 0).withColumn("rk", F.row_number().over(w)).filter("rk = 1")
               .select("drug_class", "year", F.col("hcpcs").alias("highest_priced_hcpcs")))
    d = pb.join(top, ["drug_class", "year"], "left")
    g = (d.groupBy(F.col("Rndrng_NPI").alias("npi"), "drug_class", "year").agg(
        F.max("Rndrng_Prvdr_Type").alias("specialty"), F.max("Rndrng_Prvdr_State_Abrvtn").alias("state"),
        F.max("Rndrng_Prvdr_RUCA").alias("ruca"), F.max("Rndrng_Prvdr_Ent_Cd").alias("entity_type"),
        F.sum(F.when(F.col("product_type") == "originator", F.col("units"))).alias("units_originator"),
        F.sum(F.when(F.col("product_type") == "biosimilar", F.col("units"))).alias("units_biosimilar"),
        F.sum("units").alias("units_total"), F.sum("spend").alias("spend_estimate"),
        F.sum(F.when(F.col("hcpcs") == F.col("highest_priced_hcpcs"), F.col("units"))).alias("_hp_units"),
        F.sum("Tot_Benes").alias("n_benes_total")).fillna(0, subset=["units_originator", "units_biosimilar", "_hp_units"]))
    g = (g.withColumn("biosimilar_share", F.when(F.col("units_total") > 0, F.col("units_biosimilar") / F.col("units_total")))
          .withColumn("highest_priced_product_share", F.when(F.col("units_total") > 0, F.col("_hp_units") / F.col("units_total")))
          .drop("_hp_units"))
    # pre/post counts over the whole panel (years with nonzero class units); 2022 = transition, in neither
    wk = Window.partitionBy("npi", "drug_class")
    nz = F.col("units_total") > 0
    g = (g.withColumn("n_pre2022_years", F.sum(F.when(nz & (F.col("year") <= 2021), 1).otherwise(0)).over(wk))
          .withColumn("n_post2022_years", F.sum(F.when(nz & (F.col("year") >= 2023), 1).otherwise(0)).over(wk))
          .withColumn("post_2022", (F.col("year") >= 2023).cast("int"))
          .withColumn("transition_2022", F.col("year") == 2022)
          .withColumn("payment_year", F.col("year") - 1))
    ren = {"payments_from_originator_maker": "payments_prior_year_from_originator_maker",
           "payments_from_biosimilar_makers": "payments_prior_year_from_biosimilar_makers",
           "payments_from_both_role_makers": "payments_prior_year_from_both_role_makers",
           "payments_other": "payments_prior_year_other", "total_payments": "payments_prior_year_total"}
    if pdc is not None:
        p = pdc.select("npi", "drug_class", (F.col("year") + 1).alias("year"), *[F.col(k).alias(v) for k, v in ren.items()])
        g = g.join(p, ["npi", "drug_class", "year"], "left")
        # payments are known only when the prior Open Payments year is loaded; otherwise null (not zero)
        loaded = sorted(r.pay_year for r in op_class_rows(spark).select("pay_year").distinct().collect())
        known = F.col("year").isin([y + 1 for y in loaded])
        for c in ren.values():
            g = g.withColumn(c, F.when(known, F.coalesce(F.col(c), F.lit(0.0))))
        g = g.withColumn("payments_prior_year_available", known)
    else:
        g = g.withColumn("payments_prior_year_available", F.lit(False))
        for c in ren.values():
            g = g.withColumn(c, F.lit(None).cast("double"))
    return g


def class_year(dcy: DataFrame, prod: DataFrame) -> DataFrame:
    a = (dcy.groupBy("drug_class", "year").agg(
        F.countDistinct("npi").alias("doctors"), F.sum("units_originator").alias("units_originator"),
        F.sum("units_biosimilar").alias("units_biosimilar"), F.sum("units_total").alias("units_total"),
        F.sum("spend_estimate").alias("spend_estimate"),
        F.mean("biosimilar_share").alias("mean_doctor_biosimilar_share")))
    sp = (prod.groupBy("drug_class", "year").agg(
        F.sum(F.when(F.col("product_type") == "originator", F.col("spend_estimate"))).alias("spend_originator"),
        F.sum(F.when(F.col("product_type") == "biosimilar", F.col("spend_estimate"))).alias("spend_biosimilar"),
        F.sum(F.when((F.col("product_type") == "biosimilar") & (F.col("units") > 0), 1).otherwise(0)).alias("n_biosimilar_products_active")))
    out = a.join(sp, ["drug_class", "year"])
    return (out.withColumn("biosimilar_share", F.col("units_biosimilar") / F.col("units_total"))
               .withColumn("originator_share", F.col("units_originator") / F.col("units_total"))
               .withColumn("biosimilar_spend_share", F.col("spend_biosimilar") / F.col("spend_estimate")))


def sample_1pct(spark, dcy: DataFrame, seed: int = 42) -> tuple[DataFrame, int]:
    npis = dcy.select("npi").distinct().withColumn("r", F.rand(seed)).filter("r < 0.01").select("npi")
    return dcy.join(npis, "npi"), npis.count()


def _log_step(name: str, rows: int, t0: float) -> None:
    """Print and append (step, rows, seconds) to outputs/tables/build_runtime.csv."""
    import time
    sec = round(time.time() - t0, 1)
    print(f"STEP {name} rows={rows} seconds={sec}", flush=True)
    p = Path(config.base()) / "outputs/tables/build_runtime.csv"
    new = not p.exists()
    with open(p, "a") as fh:
        if new:
            fh.write("step,rows,seconds\n")
        fh.write(f"{name},{rows},{sec}\n")


def build_all(spark) -> dict:
    """Build and write every table, one at a time, logging rows and seconds. Returns row counts."""
    import time
    res = {}
    t = time.time()
    lkc = lookup_class_codes(spark)
    write(lkc, "lookup_class_codes"); res["lookup_class_codes"] = lkc.count()
    _log_step('lookup_class_codes', res['lookup_class_codes'], t); t = time.time()
    roles = manufacturer_lookup()
    lkm = spark.createDataFrame(roles) if len(roles) else None
    if lkm is not None:
        write(lkm, "lookup_manufacturers"); res["lookup_manufacturers"] = lkm.count()
        _log_step('lookup_manufacturers', res['lookup_manufacturers'], t); t = time.time()
    asp = asp_quarterly(spark)
    write(asp, "asp_quarterly"); res["asp_quarterly"] = asp.count()
    _log_step('asp_quarterly', res['asp_quarterly'], t); t = time.time()
    pb = partb_class(spark).cache()
    prod = product_year(spark, pb, spark.read.parquet(out_dir("asp_quarterly")))
    write(prod, "product_year"); res["product_year"] = prod.count()
    _log_step('product_year', res['product_year'], t); t = time.time()
    pdy, pdc = payments_tables(spark, roles)
    if pdy is not None:
        write(pdy, "payments_doctor_year"); res["payments_doctor_year"] = pdy.count()
        _log_step('payments_doctor_year', res['payments_doctor_year'], t); t = time.time()
        write(pdc, "payments_doctor_class_year"); res["payments_doctor_class_year"] = pdc.count()
        _log_step('payments_doctor_class_year', res['payments_doctor_class_year'], t); t = time.time()
    prod = spark.read.parquet(out_dir("product_year"))
    dcy = doctor_class_year(spark, pb, prod, spark.read.parquet(out_dir("payments_doctor_class_year")) if pdc is not None else None)
    write(dcy, "doctor_class_year", partition="year"); res["doctor_class_year"] = dcy.count()
    _log_step('doctor_class_year', res['doctor_class_year'], t); t = time.time()
    dcy = spark.read.parquet(out_dir("doctor_class_year"))
    cy = class_year(dcy, prod)
    write(cy, "class_year"); res["class_year"] = cy.count()
    _log_step('class_year', res['class_year'], t); t = time.time()
    smp, n = sample_1pct(spark, dcy)
    smp = smp.cache()
    smp.coalesce(1).write.mode("overwrite").option("compression", "snappy").parquet(out_dir("sample_1pct_parquet"))
    p = analysis_root()
    smp.toPandas().to_csv(p / "sample_1pct.csv", index=False)
    res["sample_1pct"] = smp.count()
    _log_step('sample_1pct', res['sample_1pct'], t); t = time.time()
    res["sample_1pct_npis"] = n
    _log_step('sample_1pct_npis', res['sample_1pct_npis'], t); t = time.time()
    return res
