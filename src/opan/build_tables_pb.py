"""Rebuild of the manufacturer lookup (Purple Book, strict + same-corporate-family rule) and the payment tables that depend on it.
New dated folders only; existing tables are never touched. Descriptive only.

Main rule (owner decision 2026-11-18): an Open Payments entity counts for a class side if its normalized name equals the Purple Book
applicant (license holder) of a product on that side, OR it belongs to the same corporate family as such an applicant (explicit list
below). Commercial partners (Organon, Merck, Teva, Coherus, Mylan) are flagged partner_added = true and feed ONLY the sensitivity column
payments_prior_year_from_biosimilar_makers_incl_partners, never the main exposure columns.
"""
from __future__ import annotations

import glob
import json
import os
import re
import time
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from pyspark.sql import DataFrame, Window, functions as F

from . import build_tables as bt, config

TAG = os.environ.get("OPAN_PB_TAG", "20261118_pb")   # dated suffix of the output folders; the 2026-11-20 rebuild sets OPAN_PB_TAG=20261120_pb
DROP = {"inc", "llc", "ltd", "limited", "co", "corp", "corporation", "company", "sa", "ag", "lp", "the", "a", "an"}
# family name -> (regex on the normalized Open Payments name, prefixes of normalized Purple Book applicants that define its class sides)
FAMILIES = {
    "pfizer": (r"^pfizer", ("pfizer", "hospira")),          # Purple Book lists Hospira as "a Pfizer Company"
    "janssen": (r"^janssen", ("janssen",)),
    "genentech": (r"^genentech", ("genentech",)),
    "celltrion": (r"^celltrion", ("celltrion",)),
    "accord": (r"^accord healthcare", ("accord",)),
    "lupin": (r"^lupin", ("lupin",)),
}
# first-word matches that are NOT applied (likely a different business), kept for the record
EXCLUDED = {"Fresenius USA Marketing, Inc.": "first word 'Fresenius' only; believed to be a different Fresenius business (dialysis), not Fresenius Kabi",
            "Fresenius USA Manufacturing, Inc.": "same", "FRESENIUS USA INC.": "same",
            "Samsung Medison Co., Ltd.": "different Samsung business than Samsung Bioepis"}
PARTNER_PREFIXES = ("organon", "merck sharp", "teva pharmaceuticals", "coherus", "mylan")


def norm(n) -> str:
    n = re.sub(r"(?i),?\s*a pfizer company", "", str(n)).lower().replace("&", " and ")
    return " ".join(t for t in re.sub(r"[^a-z0-9 ]", " ", n).split() if t not in DROP)


def _out(name: str) -> Path:
    p = Path(config.base()) / "data/analysis" / name
    if p.exists():
        raise FileExistsError(f"{p} exists; refusing to overwrite")
    return p


def _op_makers():
    """Open Payments manufacturers summed over every loaded year. Returns (table, sorted years)."""
    T = Path(config.base()) / "outputs/tables"
    files = sorted(glob.glob(str(T / "op_20*_manufacturers_all.csv")))
    years = sorted(int(Path(f).name.split("_")[1]) for f in files)
    mk = pd.concat([pd.read_csv(f, dtype={"maker_id": str}) for f in files])
    mk = mk.groupby("maker_id").agg(maker_name=("maker_name", lambda s: s.value_counts().index[0]), rows=("rows", "sum"), usd=("usd", "sum")).reset_index()
    mk["norm"] = mk.maker_name.map(norm)
    return mk, years


def build_lookup() -> pd.DataFrame:
    """Strict (exact name) + same-family rows + partner-flag rows. Returns the lookup and writes the dated Parquet folder."""
    root = Path(config.base())
    ar = pd.read_csv(root / "outputs/tables/pb_applicant_roles_20261118.csv")
    prov = pd.read_parquet(root / "data/analysis/lookup_manufacturers")
    mk, years = _op_makers()
    RC, UC = f"op_rows_{years[0]}_{years[-1]}", f"op_usd_{years[0]}_{years[-1]}"     # labelled with the years actually loaded
    PB_FILE = "purplebook-search-October-data-download_20261118.csv"
    ar["norm"] = ar.Applicant.map(norm)
    # strict rule recomputed here (exact normalized name of a Purple Book applicant) so manufacturers that only appear in newly loaded years are found
    strict_rows = []
    for s_ in ar.itertuples():
        for e in mk[mk.norm == s_.norm].itertuples():
            strict_rows.append({"maker_id": e.maker_id, "maker_name": e.maker_name, "drug_class": s_.drug_class, "role": s_.role, "pb_applicant": s_.Applicant,
                                "pb_brands": s_.brands, "pb_bla_numbers": s_.bla, "pb_brand_in_class_config": bool(s_.in_config), "pb_licensure": s_.status,
                                "match_rule": "exact_normalized_name", "partner_added": False, RC: int(e.rows), UC: float(e.usd), "source": "purple_book", "pb_file": PB_FILE})
    strict = pd.DataFrame(strict_rows)
    fam_rows = []
    for fam, (rx, prefixes) in FAMILIES.items():
        sides = ar[ar.norm.str.startswith(prefixes)]
        ents = mk[mk.norm.str.match(rx)]
        for s in sides.itertuples():
            for e in ents.itertuples():
                fam_rows.append({"maker_id": e.maker_id, "maker_name": e.maker_name, "drug_class": s.drug_class, "role": s.role, "pb_applicant": s.Applicant,
                                 "pb_brands": s.brands, "pb_bla_numbers": s.bla, "pb_brand_in_class_config": bool(s.in_config), "pb_licensure": s.status,
                                 "match_rule": f"same_corporate_family:{fam}", "partner_added": False, RC: int(e.rows),
                                 UC: float(e.usd), "source": "purple_book", "pb_file": PB_FILE})
    fam_df = pd.DataFrame(fam_rows)
    main = pd.concat([strict, fam_df], ignore_index=True)
    # one row per maker x class; keep the strict row if both rules hit; several applicants of one family merge their brand lists
    main = main.sort_values("match_rule", key=lambda s: s.ne("exact_normalized_name")).groupby(["maker_id", "drug_class"], as_index=False).agg(
        maker_name=("maker_name", "first"), role=("role", lambda s: "both" if len(set(s)) > 1 else s.iloc[0]),
        pb_applicant=("pb_applicant", lambda s: "; ".join(sorted(set(s)))), pb_brands=("pb_brands", lambda s: "; ".join(sorted(set("; ".join(s).split("; "))))),
        pb_bla_numbers=("pb_bla_numbers", lambda s: "; ".join(sorted(set("; ".join(s).split("; "))))), pb_brand_in_class_config=("pb_brand_in_class_config", "max"),
        pb_licensure=("pb_licensure", lambda s: "; ".join(sorted(set(s)))), match_rule=("match_rule", "first"), partner_added=("partner_added", "max"),
        **{RC: (RC, "first"), UC: (UC, "first")}, source=("source", "first"), pb_file=("pb_file", "first"))
    assert not (main.role == "both").any(), "an entity is on both sides of one class"
    # partner flag rows: company names from the provisional lookup, class pairs from its payment evidence; never in main columns
    pv = prov[prov.maker_name.map(norm).str.startswith(PARTNER_PREFIXES)][["maker_id", "maker_name", "drug_class"]].drop_duplicates()
    pv = pv.merge(mk[["maker_id", "rows", "usd"]], on="maker_id", how="left")
    pv = pv[~pv.set_index(["maker_id", "drug_class"]).index.isin(main.set_index(["maker_id", "drug_class"]).index)]
    partners = pd.DataFrame({"maker_id": pv.maker_id, "maker_name": pv.maker_name, "drug_class": pv.drug_class, "role": "biosimilar", "pb_applicant": None,
                             "pb_brands": None, "pb_bla_numbers": None, "pb_brand_in_class_config": None, "pb_licensure": None,
                             "match_rule": "commercial_partner (general knowledge; not in Purple Book)", "partner_added": True,
                             RC: pv.rows.astype("Int64"), UC: pv.usd, "source": "open_payments_names_partner_flag",
                             "pb_file": PB_FILE})
    lk = pd.concat([main, partners], ignore_index=True)
    lk[RC] = lk[RC].astype("Int64")
    d = _out(f"lookup_manufacturers_{TAG}")
    d.mkdir(parents=True)
    tbl = pa.Table.from_pandas(lk, preserve_index=False)
    pq.write_table(tbl, d / "part-00000.parquet", compression="snappy")
    sd = Path(config.base()) / "data/analysis/schemas"
    (sd / f"lookup_manufacturers_{TAG}.json").write_text(json.dumps({"type": "struct", "fields": [{"name": f.name, "type": str(f.type)} for f in tbl.schema]}, indent=2))
    lk.drop(columns=["pb_file"]).to_csv(Path(config.base()) / f"outputs/tables/lookup_manufacturers_{TAG}.csv", index=False)
    return lk


# ------------------------------------------------------------------ payments (copy of build_tables.payments_tables + partner column)
def payments_tables_pb(spark, lk: pd.DataFrame):
    op = bt.op_class_rows(spark).filter(F.col("npi").isNotNull())
    roles = lk[~lk.partner_added][["maker_id", "drug_class", "role"]]
    partners = lk[lk.partner_added][["maker_id", "drug_class"]].assign(is_partner=True)
    any_role = spark.createDataFrame(roles.groupby("maker_id").role.agg(
        lambda s: "both" if len(set(s)) > 1 or "both" in set(s) else s.iloc[0]).reset_index(name="any_role"))
    p_any = spark.createDataFrame(partners[["maker_id"]].drop_duplicates().assign(partner_any=True))
    o = op.join(any_role, "maker_id", "left").join(p_any, "maker_id", "left")
    nature = (o.groupBy("npi", "pay_year", "nature").agg(F.sum("amount").alias("u"))
                .withColumn("r", F.row_number().over(Window.partitionBy("npi", "pay_year").orderBy(F.desc("u"), F.asc("nature"))))  # nature name breaks ties on dollars (deterministic label)
                .filter("r = 1").select("npi", "pay_year", F.col("nature").alias("top_nature_of_payment")))
    partner_amt = F.when((F.col("partner_any") == True) & F.col("any_role").isNull(), F.col("amount"))  # noqa: E712
    pdy = (o.groupBy("npi", "pay_year").agg(
        F.sum("amount").alias("total_payments"), F.sum(F.col("n_payments").cast("double")).alias("n_payments"),
        F.sum(F.when(F.col("any_role") == "originator", F.col("amount"))).alias("payments_from_originator_maker"),
        F.sum(F.when(F.col("any_role") == "biosimilar", F.col("amount"))).alias("payments_from_biosimilar_makers"),
        F.sum(F.when(F.col("any_role") == "both", F.col("amount"))).alias("payments_from_both_role_makers"),
        F.sum(F.when(F.col("any_role").isNull(), F.col("amount"))).alias("payments_other"),
        F.sum(partner_amt).alias("_partner"),
    ).join(nature, ["npi", "pay_year"], "left").withColumnRenamed("pay_year", "year")
       .fillna(0, subset=["payments_from_originator_maker", "payments_from_biosimilar_makers", "payments_from_both_role_makers", "payments_other", "_partner"]))
    pdy = (pdy.withColumn("payments_from_biosimilar_makers_incl_partners", F.col("payments_from_biosimilar_makers") + F.col("_partner"))
              .drop("_partner")
              .select("npi", "year", "total_payments", "n_payments", "payments_from_originator_maker", "payments_from_biosimilar_makers",
                      "payments_from_biosimilar_makers_incl_partners", "payments_from_both_role_makers", "payments_other", "top_nature_of_payment"))
    classes_df = spark.createDataFrame(pd.DataFrame({"drug_class": sorted(lk.drug_class.unique())}))
    rl = spark.createDataFrame(roles)
    pt = spark.createDataFrame(partners)
    oc = (o.drop("any_role", "partner_any").crossJoin(classes_df).join(rl, ["maker_id", "drug_class"], "left")
            .join(pt, ["maker_id", "drug_class"], "left"))
    pc_amt = F.when((F.col("is_partner") == True) & F.col("role").isNull(), F.col("amount"))  # noqa: E712
    pdc = (oc.groupBy("npi", "pay_year", "drug_class").agg(
        F.sum("amount").alias("total_payments"),
        F.sum(F.when(F.col("role") == "originator", F.col("amount"))).alias("payments_from_originator_maker"),
        F.sum(F.when(F.col("role") == "biosimilar", F.col("amount"))).alias("payments_from_biosimilar_makers"),
        F.sum(F.when(F.col("role") == "both", F.col("amount"))).alias("payments_from_both_role_makers"),
        F.sum(F.when(F.col("role").isNull(), F.col("amount"))).alias("payments_other"),
        F.sum(pc_amt).alias("_partner"))
        .withColumnRenamed("pay_year", "year")
        .fillna(0, subset=["payments_from_originator_maker", "payments_from_biosimilar_makers", "payments_from_both_role_makers", "payments_other", "_partner"]))
    pdc = (pdc.withColumn("payments_from_biosimilar_makers_incl_partners", F.col("payments_from_biosimilar_makers") + F.col("_partner")).drop("_partner")
              .select("npi", "year", "drug_class", "total_payments", "payments_from_originator_maker", "payments_from_biosimilar_makers",
                      "payments_from_biosimilar_makers_incl_partners", "payments_from_both_role_makers", "payments_other"))
    return pdy, pdc


def doctor_class_year_pb(spark, pb: DataFrame, prod: DataFrame, pdc: DataFrame) -> DataFrame:
    """Existing builder (main columns) plus the sensitivity column placed right after payments_prior_year_from_biosimilar_makers."""
    main_cols = pdc.drop("payments_from_biosimilar_makers_incl_partners")
    g = bt.doctor_class_year(spark, pb, prod, main_cols)
    p = pdc.select("npi", "drug_class", (F.col("year") + 1).alias("year"),
                   F.col("payments_from_biosimilar_makers_incl_partners").alias("payments_prior_year_from_biosimilar_makers_incl_partners"))
    g = g.join(p, ["npi", "drug_class", "year"], "left")
    c = "payments_prior_year_from_biosimilar_makers_incl_partners"
    g = g.withColumn(c, F.when(F.col("payments_prior_year_available"), F.coalesce(F.col(c), F.lit(0.0))))
    cols = [x for x in g.columns if x != c]
    i = cols.index("payments_prior_year_from_biosimilar_makers") + 1
    return g.select(*cols[:i], c, *cols[i:])


def _log_step(name: str, rows: int, t0: float) -> None:
    sec = round(time.time() - t0, 1)
    print(f"STEP {name} rows={rows} seconds={sec}", flush=True)
    p = Path(config.base()) / "outputs/tables/build_runtime_pb.csv"
    new = not p.exists()
    with open(p, "a") as fh:
        if new:
            fh.write("step,rows,seconds\n")
        fh.write(f"{name},{rows},{sec}\n")


def rebuild(spark) -> dict:
    res, t = {}, time.time()
    lk = build_lookup()
    res["lookup"] = len(lk)
    _log_step(f"lookup_manufacturers_{TAG}", len(lk), t); t = time.time()
    for n in (f"payments_doctor_year_{TAG}", f"payments_doctor_class_year_{TAG}", f"doctor_class_year_{TAG}"):
        _out(n)   # fail before any Spark work if a target exists
    pdy, pdc = payments_tables_pb(spark, lk)
    n1 = f"payments_doctor_year_{TAG}"; bt.write(pdy, n1); res[n1] = pdy.count(); _log_step(n1, res[n1], t); t = time.time()
    n2 = f"payments_doctor_class_year_{TAG}"; bt.write(pdc, n2); res[n2] = pdc.count(); _log_step(n2, res[n2], t); t = time.time()
    pb = bt.partb_class(spark).cache()
    prod = spark.read.parquet(bt.out_dir("product_year"))
    dcy = doctor_class_year_pb(spark, pb, prod, spark.read.parquet(bt.out_dir(n2)))
    n3 = f"doctor_class_year_{TAG}"; bt.write(dcy, n3, partition="year"); res[n3] = dcy.count(); _log_step(n3, res[n3], t)
    return res
