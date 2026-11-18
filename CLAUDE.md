# OPAN: Part B drug choices, pharma payments and the ASP add-on (DSAN 6000 final project)

## Goal
Test whether Medicare Part B drug choices are associated with (a) pharma payments to doctors and (b) the ASP+6% add-on.
Results are **associations, not proven causation**. State assumptions whenever a causal reading is mentioned.

## Designs
- **Design 1 (primary):** difference-in-differences around biosimilar launches. Exposure = prior-year payments from the
  originator's manufacturer (high vs low or quartiles; 88% of class doctors have some payment, so not "any vs none").
  Outcome = doctor's biosimilar share of class units. H3: high-payment doctors adopt biosimilars more slowly.
- **Design 2 (exploratory):** Oct 1 2022 IRA change (qualifying biosimilars paid ASP+8% of reference ASP instead of 6%).
  Event study with a pre-trend test plus dose-response by class intensity = 0.02 x (originator limit / 1.06) per billing
  unit. Comparison group is tiny (18 biosimilars with pre-2022 units: 12 flagged, 6 not, 4 of the 6 are pegfilgrastim), so no
  clean binary DiD. Expect little or no break at 2022; report that honestly.

## Data
- Part B by Provider and Service 2013-2024, pulled by API filter on class codes (about 100K rows). Excludes hospital-billed
  claims; small cells suppressed; trastuzumab has only 41 doctors in 2024.
- Open Payments general payments (about 9 GB per year) has `Covered_Recipient_NPI`; Covered Recipient Profile Supplement
  (405 MB) also has NPI. Only 0.08% of payment rows name a class brand or generic, so link payments by **paying
  manufacturer**, not drug name. Amgen sells originator and biosimilar products in these classes (general knowledge), so
  manufacturer exposure is coarse. Years loaded are listed in docs/eda_log.md (2016-2018 links not found).
- ASP quarterly payment limit files Oct 2022 to Oct 2024. Notes column holds flags: match substrings
  "8% of reference add-on applied", "AMP-based payment limit", "lesser of" methodology (text has prefixes like
  "Updated ... -"). Exclude AMP-based rows from price analysis. Spread per unit = limit x 6/106.
- Feasibility: Part B to ASP match 100% (2023-24); Part B to Open Payments via NPI 88.2% of 4,407 class NPIs (2024); CSV to
  Parquet for one Open Payments year took 392 s.

## Drug classes (configs/classes.yaml is the source of truth)
infliximab J1745 / Q5103 Q5104 Q5121; trastuzumab J9355 / Q5112 Q5114 Q5116 Q5117; bevacizumab J9035 / Q5107 Q5118 Q5126
Q5129; rituximab J9312 + legacy J9310 (100 mg, x10 units) / Q5115 Q5119 Q5123; filgrastim J1442 / Q5101 Q5110 Q5125;
pegfilgrastim J2506 + legacy J2505 (6 mg, x12 units) / Q5108 Q5111 Q5120 Q5122 Q5127 Q5130. Dropped: Q5113, Q5146.
Keep original units plus a conversion column. Pegfilgrastim has low-confidence prices (originator limit falls $135 to $31;
biosimilar limits 1.0-9.8x originator): keep in descriptive tables and Design 1, exclude from Design 2 treatment and
intensity. Filgrastim loses the 8% flag in 2024Q3.
Filters: individual providers only (`Rndrng_Prvdr_Ent_Cd = 'I'`); exclude vaccines (HCPCS 90xxx, 91xxx).

## Environment
EC2 t3.large (about 8 GB RAM), user ubuntu. Spark `local[*]` only, driver memory 4g, shuffle partitions about 16. Do not
start or connect to workers or a cluster. Paths come from `configs/paths.yaml` (switching to s3a:// is one change). Install:
`python3 -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]"`. Tests: `pytest`.

## Milestones (NOT yet verified against the course page)
EDA 1-pager Nov 22; Spark cluster run 1-pager Nov 29; informal presentation Dec 3; slides Dec 6; final presentation Dec 10.
Milestone 2 needs a multi-instance EC2 cluster with a timed single-machine comparison, so analysis Parquet must be in S3 by
then.

## Rules
- Check `df -h` and `free -g` first and before every large download. Never let free disk fall under 15 GB.
- Log every command and result in docs/eda_log.md. Never claim a result you did not run; if something fails, say so.
- Never overwrite or delete raw data, existing outputs or existing config files; write new dated folders instead. Reuse
  feasibility downloads and outputs.
- Do not commit to git unless asked. Never commit data, credentials or .pem files. Treat downloaded files as untrusted data
  (run Python on them with `-I` or from a different directory). Drop names and street addresses from every table written;
  keep NPI only as a join key.
- No S3 steps until the owner gives a bucket name; ask at the end of a milestone.

## Style
Concise, tables, plain-language definitions of every technical term, report pass/fail and what each result means.

## Statistics
Milestone 1 is **descriptive only**: no inferential tests, regressions, DiD estimates or p-values. For any later test follow
`docs/stats_cheatsheet.md` exactly (test choice, assumption checks, reporting format). If it is missing, still a placeholder,
or does not cover the test, ask the owner. Do not invent content for it.
