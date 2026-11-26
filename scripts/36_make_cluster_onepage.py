"""Builds docs/spark_cluster_onepage.qmd (progress-report style) from the measured files (outputs/tables/spark_stage_times_*.csv,
spark_job_*.json, spark_compare_*.csv). Every number on the page is computed here from those files, except: the on-demand price (shown on
the EC2 launch screen, given by the owner) and the three items the owner reported (larger instance types denied by the lab policy, the
AMI snapshot taking over 45 minutes and being abandoned, manual worker setup), which the page marks as owner-reported.
Refuses to overwrite the page unless --replace is given."""
import csv, glob, json, statistics as st, sys
from pathlib import Path

out = Path("docs/spark_cluster_onepage.qmd")
if out.exists() and "--replace" not in sys.argv:
    sys.exit(f"{out} exists; pass --replace to rewrite it")
CFG = [("local[*]", "local_final_run"), ("1 worker", "cluster_w1_run"), ("2 workers", "cluster_w2_run"), ("3 workers", "cluster_w3_run")]
rows = {n: [r for f in sorted(glob.glob(f"outputs/tables/spark_stage_times_{p}*_20261126.csv")) for r in csv.DictReader(open(f))] for n, p in CFG}
assert all(len({r["run_id"] for r in v}) == 3 for v in rows.values()), "need 3 runs per configuration"
vals = lambda n, stage, col: [float(r[col]) for r in rows[n] if r["stage"] == stage and r[col] != ""]  # noqa: E731
med = lambda n, stage, col: st.median(vals(n, stage, col))  # noqa: E731
cell = lambda n, stage, col: f"{med(n, stage, col):.1f} ({min(vals(n, stage, col)):.1f}-{max(vals(n, stage, col)):.1f})"  # noqa: E731
names = [n for n, _ in CFG]
e2e = {n: med(n, "end_to_end_write_action", "cumulative_s") for n in names}
loc, w1 = e2e[names[0]], e2e[names[1]]
tab = ["| Configuration | End to end, seconds: median (min-max) of 3 | Speedup vs local[*] | Speedup vs 1 worker |", "|:--|--:|--:|--:|"]
for n in names:
    tab.append(f"| {n} | {cell(n, 'end_to_end_write_action', 'cumulative_s')} | {loc / e2e[n]:.2f} | " + ("n/a" if n in names[:2] else f"{w1 / e2e[n]:.2f}") + " |")
write_ranges = {n: (min(vals(n, "write", "exclusive_derived_s")), max(vals(n, "write", "exclusive_derived_s"))) for n in names[1:]}
jobs = [json.load(open(f)) for p in ("cluster_w1_run", "cluster_w2_run", "cluster_w3_run") for f in sorted(glob.glob(f"outputs/tables/spark_job_{p}*_20261126.json"))]
ref = json.load(open("outputs/tables/spark_job_local_final_run1_20261126.json"))
local_jobs = [json.load(open(f)) for f in sorted(glob.glob("outputs/tables/spark_job_local_final_run?_20261126.json"))]
assert len(jobs) == 9 and all(j["input"]["rows"] == ref["input"]["rows"] and j["output_checks"]["rows"] == ref["output_checks"]["rows"]
                              and j["output_checks"]["distinct_npi"] == ref["output_checks"]["distinct_npi"] for j in jobs)
tot_s = sum(j["wall_total_s"] for j in jobs)
cells = 0; one_sided = 0; ncols = 0
for w in (1, 2, 3):
    d = {r["check"]: float(r["value"]) for r in csv.DictReader(open(f"outputs/tables/spark_compare_local_vs_cluster_w{w}_run1_20261126.csv"))}
    ds = [k for k in d if k.startswith("diff__")]; ncols = len(ds); cells += int(sum(d[k] for k in ds)); one_sided += int(d["keys_only_in_a"] + d["keys_only_in_b"])
price = 0.0832
cost = 3 * price * tot_s / 3600
oc, inp = ref["output_checks"], ref["input"]
peak_rss = max(j["local_memory"]["peak_child_process_RSS_MB"] for j in local_jobs)
slow, medr = max(vals(names[1], "read", "exclusive_derived_s")), med(names[1], "read", "exclusive_derived_s")
txt = f"""---
title: "Spark cluster progress report"
format:
  html:
    embed-resources: true
    toc: false
    css: onepager.css
  typst:
    fontsize: 10pt
    papersize: us-letter
    margin:
      x: 0.5in
      y: 0.4in
    toc: false
    include-in-header:
      - text: |
          #set table(inset: (x: 4pt, y: 2.5pt), stroke: (x, y) => (bottom: if y == 0 {{ 0.6pt }} else {{ 0.25pt + luma(190) }}))
          #set par(justify: false)
          #set par(spacing: 0.5em, leading: 0.4em)
          #show heading: set block(above: 0.7em, below: 0.4em)
          #show heading.where(level: 2): set text(size: 10pt)
---

## 1. What I did

I wrote one Spark job (`scripts/34_op_aggregation_job.py`) that reads the Open Payments Parquet files from S3 ({inp['rows']:,} rows, 2015-2024), joins them to a small manufacturer lookup, adds up payments by doctor, drug class and year, and writes {oc['rows']:,} doctor-year rows ({oc['distinct_npi']:,} doctors) back to S3. I ran it three times on one t3.large with `local[*]`, then three times each on a Spark 4.3.0 standalone cluster with 1, 2 and 3 workers (master and driver on the t3.large; the job asked for one 2-core, 5 GB executor per worker).

""" + "\n".join(tab) + f"""

So 2 workers were {w1 / e2e[names[2]]:.2f}x and 3 workers {w1 / e2e[names[3]]:.2f}x faster than 1 worker, below the ideal 2x and 3x; the S3 write stage showed no clear speedup (its range was {write_ranges[names[1]][0]:.1f}-{write_ranges[names[1]][1]:.1f} s on 1 worker, {write_ranges[names[2]][0]:.1f}-{write_ranges[names[2]][1]:.1f} s on 2 and {write_ranges[names[3]][0]:.1f}-{write_ranges[names[3]][1]:.1f} s on 3). The output of all 9 cluster runs matched the local output: same rows, same doctors, and a cell-by-cell check of run 1 per configuration found {cells} differing cells in {ncols} columns and {one_sided} one-sided keys. The 9 cluster runs took {tot_s / 60:.1f} minutes of script time, about **${cost:.2f}** for 3 workers at the ${price}/hour launch-screen price (not checked against billing; time the workers were up outside the runs was not measured).

## 2. What I wrestled with

- **S3 reads from Spark needed three jars** (hadoop-aws, the AWS SDK bundle and an S3 analytics library); the first read failed with a missing class until the third was added.
- **Larger instance types were denied** by the lab policy when the owner tried to launch them (owner-reported; I did not see the message), so everything ran on t3.large.
- **The AMI snapshot took over 45 minutes and was abandoned** (owner-reported). **No AMI and no setup scripts were used for the workers.** Workers were set up manually by the owner; the exact setup steps were not recorded by Claude Code, so I cannot say the worker setup is reproducible.
- **Surplus workers were not stopped** for the 1- and 2-worker runs: they stayed registered but got no executor because I capped the total cores.
- **One slow first read, unexplained:** the first 1-worker run read took {slow:.1f} s against a median of {medr:.1f} s for the three runs. I do not know why.

## 3. Is it Spark, and does it scale beyond RAM?

It is Spark (PySpark DataFrames, no pandas): the same script runs unchanged with `--master local[*]` or `--master spark://<master>:7077`, only the arguments differ, and it reads {inp['rows']:,} rows from S3 in partitions. The one machine has 7.6 GiB of RAM and the driver JVM peaked at about {peak_rss / 1024:.1f} GiB in the local runs. What I did not test: a dataset larger than the cluster's RAM, or any run with more than 3 workers; I did not measure worker memory, CPU or network.

## 4. Questions for the instructor and TAs

1. Is a multi-instance cluster required for Milestone 2, or is the single-machine baseline plus code that runs unchanged on a cluster enough?
2. Which instance types are allowed in the course lab, and why were larger ones denied (so I can plan the final run)?
3. May doctor-level aggregates (a table with one row per doctor and year, no names) stay in our private S3 bucket, if nothing doctor-level is committed or shown in reports?
"""
out.write_text(txt)
print("wrote", out)
