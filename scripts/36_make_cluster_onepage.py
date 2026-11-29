"""Builds docs/spark_cluster_onepage.qmd (progress-report style) from the measured files (outputs/tables/spark_stage_times_*.csv,
spark_job_*.json, spark_compare_*.csv, and the 2024 Open Payments conversion row of 09_runtime_log.csv). Every number on the page is
computed here from those files, except the on-demand price (shown on the EC2 launch screen, given by the owner), the 4.6 GB out-of-memory
kill (docs/eda_log.md, incident of 2026-11-17) and the largest analysis table size (349,974 rows, docs/scaling_notes.md).
2026-11-28: owner removed the owner-reported items (instance types, AMI, manual worker setup) and the questions section; section 3
reframed around data larger than one machine's RAM.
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
conv = [r for r in csv.DictReader(open("outputs/tables/09_runtime_log.csv")) if r["year"] == "2024" and r["step"] == "csv_to_parquet"]
assert len(conv) == 1, "need exactly one 2024 conversion row"
conv_gb, conv_rows, conv_s = float(conv[0]["gb"]), int(float(conv[0]["rows"])), float(conv[0]["seconds"])
pbp = [r for r in csv.DictReader(open("outputs/tables/09_runtime_log.csv")) if r["step"] == "partb_profile"]
assert len(pbp) == 3, "need the three Part B profile rows (2022-2024)"
pb_gb = [float(r["gb"]) for r in pbp]; pb_rows = [int(float(r["rows"])) for r in pbp]
DCY_ROWS = 97666  # rows of data/analysis/doctor_class_year_20261120_pb, counted with pyarrow on 2026-11-28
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
- **Surplus workers were not stopped** for the 1- and 2-worker runs: they stayed registered but got no executor because I capped the total cores.
- **One slow first read, unexplained:** the first 1-worker run read took {slow:.1f} s against a median of {medr:.1f} s for the three runs. I do not know why.

## 3. Is it Spark, and can it grow beyond RAM?

Yes for the heavy steps. On one machine with 7.6 GiB of RAM (laptop-sized), Spark converted the 2024 Open Payments CSV ({conv_gb:.2f} GB, {conv_rows:,} rows) to Parquet in {conv_s:.0f} s. The file is larger than the machine's memory, so Spark read it in partitions instead of loading it whole. Spark also read the full Medicare Part B files ({min(pb_gb):.1f}-{max(pb_gb):.1f} GB, {min(pb_rows) / 1e6:.1f}-{max(pb_rows) / 1e6:.1f} million rows per year, 2022-2024) for quality checks; the analysis keeps only the six drug classes where doctors choose between an original biologic and its biosimilars, and both sides are summarized before the join, so the joined doctor table is small ({DCY_ROWS:,} rows). The aggregation job reads {inp['rows']:,} rows; with `local[*]` the driver peaked at about {peak_rss / 1024:.1f} GiB. The same script also runs unchanged on a cluster (`--master local[*]` or `--master spark://<master>:7077`; only the arguments differ). One lesson: caching that whole table once ran out of memory (the Java process reached 4.6 GB and was killed), so the job does not cache it. Not everything is Spark: the price files and exploratory summaries use pandas on small tables (at most about 350,000 rows), and the models are in R. Not tested: data many times larger than RAM.
"""
out.write_text(txt)
print("wrote", out)
