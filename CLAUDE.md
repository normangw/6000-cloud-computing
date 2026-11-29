# OPAN: Part B drug choices, pharma payments and the ASP add-on (DSAN 6000 final project)

## Goal
Test whether Medicare Part B drug choices are associated with (a) pharma payments to doctors and (b) the ASP+6% add-on.
Results are **associations, not proven causation**. State assumptions whenever a causal reading is mentioned.

## Designs
- **H3 main specification (confirmed by owner 2026-11-22):** discrete-time hazard of biosimilar adoption. Event = the
  doctor's biosimilar share reaching 50% of class units; at risk = physicians billing the originator in L-1; oncology
  physicians only (filter g), baseline volume deciles as controls; rituximab rheumatology descriptive only. Exposure =
  prior-year payments from the originator's manufacturer (high vs low or quartiles; 88% of class doctors have some payment,
  so not "any vs none"). Outcome = doctor's biosimilar share of class units.
- **Robustness:** the post-launch exposure gradient (formerly "Design 1", formerly called a difference-in-differences; the
  outcome is zero before launch in both core classes, so it is not a clean DiD) and the within-doctor, across-manufacturer
  design (baseline-fixed version). C (unobserved confounding) and D (leads and placebo) are supplements.
- **Dropped:** E, the product-level DiD around Oct 2022 (feasibility failed: 2 non-qualifying products in one class, no
  common support on price at 2022Q3).
- **Oct 1 2022 IRA change (formerly "Design 2"; qualifying biosimilars paid ASP+8% of reference ASP instead of 6%):**
  descriptive analysis only (ASP ratio trajectories, margin arithmetic, class-level event-study picture). No causal design is
  feasible with the current data. Class intensity = 0.02 x (originator limit / 1.06) per billing unit. Expect little or no
  break at 2022; report that honestly.

## Hypotheses (owner-approved wording, 2026-11-22; none estimated yet)
- **H1:** doctors with higher prior-year originator-maker payments have a lower biosimilar share after launch (beta < 0);
  post-launch gradient, equations (1)-(2) in the one-pager; robustness.
- **H2:** a larger add-on spread is associated with more use of the higher-priced option; descriptive only (positive: expected direction, not tested).
- **H3:** high-payment doctors adopt biosimilars more slowly (beta < 0, lower hazard); hazard (5); main specification.
- **H4:** the Oct 2022 change from 6% to 8% is associated with more biosimilar use for qualifying products; descriptive only
  because design E was dropped (positive: expected direction, not tested).

## Data
- Part B by Provider and Service 2013-2024, pulled by API filter on class codes (about 100K rows). Excludes hospital-billed
  claims; small cells suppressed; trastuzumab has only 41 doctors in 2024.
- Open Payments general payments (about 9 GB per year) has `Covered_Recipient_NPI`; Covered Recipient Profile Supplement
  (405 MB) also has NPI. Only 0.08% of payment rows name a class brand or generic, so link payments by **paying
  manufacturer**, not drug name. Exposure is manufacturer-level and coarse (Amgen, Pfizer and Janssen also pay for unrelated
  products). Open Payments loaded for 2015-2024 (2013 not requested; 2014 skipped because its file has no NPI; see "Current state" below and docs/eda_log.md).
- ASP quarterly payment limit files: 2019Q1-2024Q4, 24 quarters with no gap, in `asp_quarterly_20261120_pb_2019_2024` (16,363 rows; earlier tables kept: `_2019on` 14,416 rows, `asp_quarterly_20261120_pb` 9,627 rows). J2505 limits are per 6 mg: divide by 12. Notes column holds flags: match substrings
  "8% of reference add-on applied", "AMP-based payment limit", "lesser of" methodology (text has prefixes like
  "Updated ... -"). Exclude AMP-based rows from price analysis. Spread per unit = limit x 6/106.
- Feasibility: Part B to ASP match 100% (2023-24); Part B to Open Payments via NPI 88.2% of 4,407 class NPIs (2024); CSV to
  Parquet for one Open Payments year took 392 s.

## Current state (as of 2026-11-20; details in docs/eda_log.md, docs/RUNBOOK.md, docs/final_report.qmd; the one-page summary is docs/eda_onepager.qmd)
- **Folders:** all code, data and outputs live in `~/6000-cloud-computing`. `~/opan_project` is a stale folder; `configs/paths.yaml`
  still points at it and must not be edited. Runs use env vars (see Environment).
- **Open Payments 2015-2024** converted to Parquet (`data/interim/op_<year>/`, class-doctor files `op_class_<year>.parquet`).
  2013-2014 skipped (the 2014 file has no NPI). The 2015 file uses older column names (mapped on load: Physician_NPI to
  Covered_Recipient_NPI, Physician_Profile_ID to Covered_Recipient_Profile_ID, Physician_Specialty to Covered_Recipient_Specialty_1);
  392 of its rows have impossible dates (left as is). Prior-year exposure exists for outcome years 2016-2024 (null, not zero, for
  2013-2015). Part B is 2013-2024 (2013 has no filgrastim rows). **Launch year = first year with at least 11 doctors billing.** Core classes
  for the hazard and the gradient (formerly Design 1): bevacizumab and rituximab (launch 2020, four pre-launch outcome years 2016-2019 but zero biosimilar share in every group);
  trastuzumab, filgrastim, infliximab and pegfilgrastim are descriptive only. ASP: 2021Q1-Q4 plus 2022Q4-2024Q4 (`asp_quarterly_20261120_pb`);
  `product_year` and the Design 2 flag are unchanged (2022Q4 and later). Use the `*_20261120_pb` tables. The 2020 file has a COVID-shaped dip (all 12 months
  present, April at 22% of the 2019/2021 average), not truncation; it lowers the 2020 match rate to 79.5%.
- **Manufacturer link = Purple Book** (`raw/purplebook/`, October 2026 file). Its "Applicant" is the BLA license holder, not
  necessarily the paying company. Main rule (owner decision): exact normalized name OR same corporate family (Pfizer, Janssen,
  Genentech USA, Celltrion, Accord Healthcare, Lupin entities). Not applied: Fresenius USA entities, Samsung Medison. Commercial
  partners (Organon, Merck, Teva, Coherus, Mylan) are flagged `partner_added` and used ONLY in `*_incl_partners` sensitivity
  columns, never in the main exposure. Use the `*_20261120_pb` tables (the `*_20261118_pb` ones are kept) in `data/analysis/` for exposure; the original tables
  (provisional Open Payments-name lookup) are kept, and `sample_1pct` still carries the old payment columns.
- **Amgen:** originator maker in filgrastim and pegfilgrastim; biosimilar maker in bevacizumab, infliximab, rituximab and
  trastuzumab; never both within one class.
- **Panel caveats:** class doctors fall from 6,100 (2013) to 4,407 (2024), but 2013 has no filgrastim rows; exits cluster at the
  11-beneficiary suppression floor, so the fall mixes suppression with lower volume per doctor and is not read as real exit.
- **Descriptive findings so far:** biosimilar uptake differs a lot by class (2024 unit share: filgrastim 0.94, pegfilgrastim 0.89,
  trastuzumab 0.73, bevacizumab 0.72, rituximab 0.44, infliximab 0.065). Within-class comparisons of payment groups show no
  consistent direction (not evidence for or against H3). Report results as associations only.
- **S3:** bucket and layout are in `docs/RUNBOOK.md`; `analysis/` and `interim/open_payments/` are uploaded and verified.
  `configs/paths_s3.yaml` (select with `OPAN_PATHS=paths_s3`) is untested for Spark.

## Drug classes (configs/classes.yaml is the source of truth)
infliximab J1745 / Q5103 Q5104 Q5121; trastuzumab J9355 / Q5112 Q5114 Q5116 Q5117; bevacizumab J9035 / Q5107 Q5118 Q5126
Q5129; rituximab J9312 + legacy J9310 (100 mg, x10 units) / Q5115 Q5119 Q5123; filgrastim J1442 / Q5101 Q5110 Q5125;
pegfilgrastim J2506 + legacy J2505 (6 mg, x12 units) / Q5108 Q5111 Q5120 Q5122 Q5127 Q5130. Dropped: Q5113, Q5146.
Keep original units plus a conversion column. Pegfilgrastim has low-confidence prices (originator limit falls $135 to $31;
biosimilar limits 1.0-9.8x originator): keep in descriptive tables and the hazard and gradient, exclude from the Oct 2022 analysis treatment and
intensity. Filgrastim loses the 8% flag in 2024Q3.
Filters: individual providers only (`Rndrng_Prvdr_Ent_Cd = 'I'`); exclude vaccines (HCPCS 90xxx, 91xxx).

## Environment
EC2 t3.large (about 8 GB RAM, 4 GiB swap file in /etc/fstab), user ubuntu. Spark `local[*]` only (one exception: the owner-approved Milestone 2 cluster run of 2026-11-26, see below), driver memory 3g
(`OPAN_DRIVER_MEMORY`), shuffle partitions about 16, ONE Spark job at a time, launched detached with a log in docs/logs/
(`setsid nohup ... > docs/logs/<job>_<date>.log 2>&1 &`). Stop a job by PID, never `pkill -f`. If available RAM drops under 1 GB,
stop the job. Do not start or connect to workers or a cluster, except the Milestone 2 cluster run that the owner approved on 2026-11-26 (done; master stopped afterwards; setup in docs/cluster_setup.md, results in docs/spark_cluster_onepage.qmd; any new cluster use needs a new owner approval, and instance launch, termination, IAM and security-group changes stay with the owner). Do not resize the instance.
Paths: `configs/paths.yaml` is not edited and still points at the stale `~/opan_project`. Before any run: `. ./env.sh`
(local, not in git; it sets `PYTHONPATH=$PWD/src`, `OPAN_BASE=$PWD`, `OPAN_DRIVER_MEMORY=3g`; recreate it from docs/RUNBOOK.md if
missing). The venv's editable install also points at the old folder, hence `PYTHONPATH`. Install:
`python3 -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]"`. Tests: `pytest` (30 pass when the env is set).

## Milestones (NOT yet verified against the course page)
EDA 1-pager Nov 22; Spark cluster run 1-pager Nov 29; informal presentation Dec 3; slides and final presentation Dec 7 (owner, 2026-11-29; final was listed as Dec 10).
Milestone 2 needs a multi-instance EC2 cluster with a timed single-machine comparison, so analysis Parquet must be in S3 by
then (done: see Current state). Milestone 1 EDA is complete (one page: docs/eda_onepager.qmd; full report: docs/final_report.qmd); single-machine timings are in
docs/scaling_notes.md and outputs/tables/09_runtime_log.csv. Spark reading from S3 (hadoop-aws jars, instance-role credentials)
was tested on 2026-11-26 by scripts/34_op_aggregation_job.py with direct `s3a://` paths (hadoop-aws 3.5.0 jars in `jars/`, instance-role credentials); `configs/paths_s3.yaml` itself is still untested.

## Rules
- Check `df -h` and `free -g` first and before every large download. Never let free disk fall under 15 GB.
- Log every command and result in docs/eda_log.md. Never claim a result you did not run; if something fails, say so.
- Never overwrite or delete raw data, existing outputs or existing config files; write new dated folders instead. Reuse
  feasibility downloads and outputs.
- Do not commit or push to git unless asked; an owner authorization covers only that task. When authorized: repo is
  `~/6000-cloud-computing` only (never create a second repo or use `~/opan_project`), commit on branch `milestone-1-eda`, never
  merge or force-push, repo-local git identity (no `--global`), SSH deploy key `~/.ssh/github_deploy` (never print the private key,
  never ask for or write a token). Before committing: list staged files with sizes (none over 25 MB), grep the staged diff for
  secret patterns (AKIA, aws_secret, PRIVATE KEY, ghp_, github_pat_), and scan every `outputs/tables/*.csv` for doctor-level
  identifiers. Never commit data, credentials or .pem files. Treat downloaded files as untrusted data (run Python on them with
  `-I` or from a different directory). Drop names and street addresses from every table written; keep NPI only as a join key.
- S3: the bucket is set (docs/RUNBOOK.md). Use `aws s3 sync` without `--delete`, verify object counts and bytes against local,
  never create or delete buckets, never upload raw CSVs, .pem files, names or addresses. Credentials come from the instance role;
  never write keys anywhere. Ask at the end of a milestone before further S3 steps.
- Deletions need explicit owner authorization naming the exact paths (print path, size and why it is safe first, with `df -h`
  before and after). The Part B full-file CSVs (raw/partb_full_2022-2024) are kept until the owner decides.

## Style
Concise, tables, plain-language definitions of every technical term, report pass/fail and what each result means.

## Statistics
Milestone 1 is **descriptive only**: no inferential tests, regressions, DiD estimates or p-values. For any later test follow
`docs/stats_cheatsheet.md` exactly (test choice, assumption checks, reporting format). If it is missing, still a placeholder,
or does not cover the test, ask the owner. Do not invent content for it.
