"""Milestone 2 scaling job: Open Payments payments by doctor, drug class and year (all NPIs, 2015-2024).

One script that runs unchanged with --master local[*] and on a Spark cluster; only the command-line arguments differ.

Pipeline (same logic as the payments_doctor_class_year builder, applied to the FULL Open Payments table, not only class doctors):
  read      interim/open_payments/op_<year>/full.parquet, columns npi, program_year, maker_id, amount, n_payments
  join      type conversion (program_year -> int year, n_payments -> double, drop rows with a null NPI) fused with a broadcast
            join to a wide manufacturer-role lookup (Purple Book, main rule only: partner_added = false)
  aggregate group by (npi, year): total, n_payments, and for each of the six classes the sum of payments from
            originator-side and from biosimilar-side makers
  write     one wide Parquet table (npi, year, total_payments, n_payments, <class>__originator, <class>__biosimilar)

Timing: Spark is lazy and fuses stages, so each stage is timed as a cumulative action (a scan, then scan + convert + join, then
+ aggregate); the last action is the real write, which runs the whole pipeline once. Exclusive stage times are derived by
subtraction and include repeated S3 scans. The end-to-end figure is the write action. Stage times go to a small CSV
(spark_stage_times_<run-id>.csv) and a results JSON; neither holds any NPI or doctor-level value.

Aggregates only are printed or saved in the results JSON (no NPI or doctor-level value). The output table itself is doctor-level
and is written to the path given by --out (never committed). Existing outputs are never overwritten (Spark errorifexists).
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import signal
import sys
import threading
import time
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--master", default="local[*]")
ap.add_argument("--op-base", required=True, help="folder holding op_<year>/full.parquet (local path or s3a://...)")
ap.add_argument("--lookup", required=True, help="lookup_manufacturers_20261120_pb folder (local path or s3a://...)")
ap.add_argument("--out", required=True, help="output folder for this run (must not exist)")
ap.add_argument("--run-id", required=True)
ap.add_argument("--years", default="2015-2024", help="a-b or comma list")
ap.add_argument("--driver-memory", default=os.environ.get("OPAN_DRIVER_MEMORY", "3g"))
ap.add_argument("--executor-memory", default=None)
ap.add_argument("--shuffle-partitions", type=int, default=16)
ap.add_argument("--jars", default="", help="comma list of jars (hadoop-aws, aws sdk bundle) for s3a://")
ap.add_argument("--region", default="us-east-1")
ap.add_argument("--instance-type", default="not recorded")
ap.add_argument("--workers", type=int, default=0, help="label only: number of standalone workers registered (0 = local mode)")
ap.add_argument("--executor-cores", type=int, default=None)
ap.add_argument("--cores-max", type=int, default=None, help="standalone only: cap on total cores (2 per worker with --executor-cores 2)")
ap.add_argument("--local-jars", default="", help="colon-separated jar paths that already exist on the driver AND on every worker (put on the classpath, nothing is shipped)")
ap.add_argument("--driver-host", default=None, help="private IP of this machine when the master is spark://... (workers connect back to it)")
ap.add_argument("--driver-port", type=int, default=40000)
ap.add_argument("--block-manager-port", type=int, default=40001)
ap.add_argument("--results-dir", default="outputs/tables")
ap.add_argument("--ram-floor-kb", type=int, default=1048576, help="stop the job if MemAvailable stays below this (local machine only)")
a = ap.parse_args()

if "-" in a.years:
    lo, hi = a.years.split("-"); years = list(range(int(lo), int(hi) + 1))
else:
    years = [int(y) for y in a.years.split(",")]
res_path = Path(a.results_dir) / f"spark_job_{a.run_id}.json"
if res_path.exists():
    sys.exit(f"{res_path} exists; refusing to overwrite")

# ---------------------------------------------------------------- memory monitor (this machine only)
mem = {"min_available_kb": None, "peak_child_rss_kb": 0, "stopped": False}
_stop = threading.Event()


def _children(pid):
    out = []
    for d in os.listdir("/proc"):
        if d.isdigit():
            try:
                st = open(f"/proc/{d}/stat").read().rsplit(")", 1)[1].split()
                if int(st[1]) == pid:
                    out.append(int(d))
            except Exception:
                pass
    return out


def _rss_kb(pid):
    try:
        return int(open(f"/proc/{pid}/statm").read().split()[1]) * 4
    except Exception:
        return 0


def monitor():
    low = 0
    while not _stop.wait(2.0):
        try:
            avail = int([l for l in open("/proc/meminfo") if l.startswith("MemAvailable")][0].split()[1])
        except Exception:
            continue
        mem["min_available_kb"] = avail if mem["min_available_kb"] is None else min(mem["min_available_kb"], avail)
        mem["peak_child_rss_kb"] = max(mem["peak_child_rss_kb"], sum(_rss_kb(c) for c in _children(os.getpid())))
        low = low + 1 if avail < a.ram_floor_kb else 0
        if low >= 3 and a.master.startswith("local"):
            mem["stopped"] = True
            print(f"MemAvailable under {a.ram_floor_kb} kB three times in a row ({avail} kB): stopping the job", flush=True)
            for c in _children(os.getpid()):
                try: os.kill(c, signal.SIGTERM)
                except Exception: pass
            os.kill(os.getpid(), signal.SIGTERM)


threading.Thread(target=monitor, daemon=True).start()

# ---------------------------------------------------------------- Spark session
from pyspark.sql import SparkSession, functions as F  # noqa: E402

t_all = time.perf_counter()
b = (SparkSession.builder.master(a.master).appName(f"opan_{a.run_id}")
     .config("spark.driver.memory", a.driver_memory)
     .config("spark.sql.shuffle.partitions", str(a.shuffle_partitions))
     .config("spark.ui.enabled", "false")
     .config("spark.hadoop.fs.s3a.endpoint.region", a.region))
if a.executor_memory:
    b = b.config("spark.executor.memory", a.executor_memory)
if a.executor_cores:
    b = b.config("spark.executor.cores", str(a.executor_cores))
if a.master.startswith("spark://"):
    b = b.config("spark.driver.bindAddress", "0.0.0.0").config("spark.driver.port", str(a.driver_port)).config("spark.blockManager.port", str(a.block_manager_port))
    if a.driver_host:
        b = b.config("spark.driver.host", a.driver_host)
if a.jars:
    b = b.config("spark.jars", a.jars)
if a.local_jars:
    b = b.config("spark.driver.extraClassPath", a.local_jars).config("spark.executor.extraClassPath", a.local_jars)
if a.cores_max:
    b = b.config("spark.cores.max", str(a.cores_max))
spark = b.getOrCreate()
spark.sparkContext.setLogLevel("ERROR")
t_session = time.perf_counter() - t_all
print(f"run {a.run_id} master {a.master} spark {spark.version} session start {t_session:.1f}s", flush=True)

# ---------------------------------------------------------------- setup: small lookup (not timed as a stage)
t0 = time.perf_counter()
lk = (spark.read.parquet(a.lookup).filter(~F.col("partner_added").cast("boolean"))
      .select("maker_id", "drug_class", "role"))
classes = sorted(r.drug_class for r in lk.select("drug_class").distinct().collect())
wide = lk.groupBy("maker_id").pivot("drug_class", classes).agg(F.first("role"))
for k in classes:
    wide = wide.withColumnRenamed(k, f"role_{k}")
wide = wide.cache(); n_makers = wide.count()
t_setup = time.perf_counter() - t0

paths = [f"{a.op_base.rstrip('/')}/op_{y}/full.parquet" for y in years]
raw = spark.read.parquet(*paths).select("npi", "program_year", "maker_id", "amount", "n_payments")
conv = (raw.withColumn("year", F.col("program_year").cast("int")).withColumn("n", F.col("n_payments").cast("double"))
        .filter(F.col("npi").isNotNull()).select("npi", "year", "maker_id", "amount", "n"))
joined = conv.join(F.broadcast(wide), "maker_id", "left")
aggs = [F.sum("amount").alias("total_payments"), F.sum("n").alias("n_payments")]
for k in classes:
    for r in ("originator", "biosimilar"):
        aggs.append(F.sum(F.when(F.col(f"role_{k}") == r, F.col("amount"))).alias(f"{k}__{r}"))
agg = joined.groupBy("npi", "year").agg(*aggs)


def timed(fn):
    t = time.perf_counter(); out = fn(); return time.perf_counter() - t, out


noop = lambda df: df.write.format("noop").mode("overwrite").save()  # noqa: E731
cum = {}
cum["read"], inp = timed(lambda: raw.agg(F.count("*").alias("rows"), F.count("npi").alias("npi_nn"), F.count("program_year").alias("py_nn"),
                                         F.count("maker_id").alias("mk_nn"), F.sum("amount").alias("amount_sum"), F.count("n_payments").alias("n_nn")).collect()[0])
print(f"read (scan of 5 columns) {cum['read']:.1f}s rows {inp['rows']}", flush=True)
cum["join"], _ = timed(lambda: noop(joined)); print(f"+convert+join {cum['join']:.1f}s (cumulative)", flush=True)
cum["aggregate"], _ = timed(lambda: noop(agg)); print(f"+aggregate {cum['aggregate']:.1f}s (cumulative)", flush=True)
cum["write"], _ = timed(lambda: agg.write.mode("errorifexists").parquet(a.out)); print(f"+write {cum['write']:.1f}s (whole pipeline once, to {a.out.split('//')[0]})", flush=True)

# ---------------------------------------------------------------- verification of the written table (not timed as a stage)
t0 = time.perf_counter()
o = spark.read.parquet(a.out)
cols = [c for c in o.columns if c not in ("npi", "year")]
chk = o.agg(F.count("*").alias("rows"), F.countDistinct("npi").alias("distinct_npi"),
            *[F.sum(c).alias(f"sum__{c}") for c in cols]).collect()[0].asDict()
per_year = {r["year"]: (r["rows"], r["total"]) for r in o.groupBy("year").agg(F.count("*").alias("rows"), F.sum("total_payments").alias("total")).collect()}
t_verify = time.perf_counter() - t0
_stop.set()

excl, prev = {}, 0.0
for k in ("read", "join", "aggregate", "write"):
    excl[k] = cum[k] - (prev if k != "read" else 0.0); prev = cum[k]
result = {
    "run_id": a.run_id, "master": ("standalone" if a.master.startswith("spark://") else a.master), "workers": a.workers, "instance_type": a.instance_type, "years": years, "op_base": a.op_base.split("//")[0] + "//...",
    "out_scheme": a.out.split("//")[0], "spark": spark.version, "python": platform.python_version(),
    "shuffle_partitions": a.shuffle_partitions, "driver_memory": a.driver_memory, "executor_memory": a.executor_memory,
    "session_start_s": round(t_session, 2), "lookup_setup_s": round(t_setup, 2), "wall_total_s": round(time.perf_counter() - t_all, 2), "verify_s": round(t_verify, 2),
    "stage_cumulative_s": {k: round(v, 2) for k, v in cum.items()}, "stage_exclusive_derived_s": {k: round(v, 2) for k, v in excl.items()},
    "end_to_end_write_action_s": round(cum["write"], 2),
    "input": {k: (float(v) if k == "amount_sum" else int(v)) for k, v in inp.asDict().items()},
    "n_makers_in_wide_lookup": n_makers, "classes": classes,
    "output_checks": {k: (float(v) if v is not None and k.startswith("sum__") else (int(v) if v is not None else None)) for k, v in chk.items()},
    "output_rows_by_year": {int(k): [int(v[0]), float(v[1])] for k, v in sorted(per_year.items())},
    "local_memory": {"min_MemAvailable_MB": None if mem["min_available_kb"] is None else round(mem["min_available_kb"] / 1024),
                     "peak_child_process_RSS_MB": round(mem["peak_child_rss_kb"] / 1024), "stopped_by_ram_guard": mem["stopped"]},
}
res_path.write_text(json.dumps(result, indent=1))
csv_path = Path(a.results_dir) / f"spark_stage_times_{a.run_id}.csv"
with open(csv_path, "x") as fh:
    fh.write("run_id,config,workers,stage,cumulative_s,exclusive_derived_s\n")
    cfg = "standalone" if a.master.startswith("spark://") else "local"
    for k in ("read", "join", "aggregate", "write"):
        fh.write(f"{a.run_id},{cfg},{a.workers},{k},{cum[k]:.2f},{excl[k]:.2f}\n")
    fh.write(f"{a.run_id},{cfg},{a.workers},end_to_end_write_action,{cum['write']:.2f},\n")
    fh.write(f"{a.run_id},{cfg},{a.workers},session_start,{t_session:.2f},\n")
    fh.write(f"{a.run_id},{cfg},{a.workers},wall_total_incl_setup_and_verify,{time.perf_counter() - t_all:.2f},\n")
print(json.dumps({k: result[k] for k in ("run_id", "master", "wall_total_s", "stage_cumulative_s", "stage_exclusive_derived_s", "local_memory")}, indent=1), flush=True)
print("output rows", result["output_checks"]["rows"], "distinct npi", result["output_checks"]["distinct_npi"], flush=True)
spark.stop()
