# EDA one-pager: Part B biologics, pharma payments and the ASP add-on

*Associations only. Nothing here is an estimate, a test or a causal claim. Payments are legal disclosures; nothing here implies wrongdoing by any company or doctor.*

## Data processing diagram

Every number is taken from `docs/eda_log.md` or `outputs/tables/` (sources listed under the diagram). Figure files: `outputs/figures/11_data_processing_flow.png` and `.mmd` (Mermaid); see `docs/figures_index.md`.

```text
+--------------------------------------------------------------------------------------------------+
| 1. RAW SOURCES                                                                                   |
|   - Part B by Provider and Service 2013-2024: 99,948 class-code rows (33 codes)                  |
|   - Open Payments general payments 2015-2024: 117,174,368 rows (sum of 10 yearly files, 91       |
|     columns each)                                                                                |
|   - ASP quarterly files: 9,627 rows (2021Q1-Q4 and 2022Q4-2024Q4)                                |
|   - FDA Purple Book (October 2026 file): 2,256 rows in the full table                            |
+--------------------------------------------------------------------------------------------------+
        |
        |  CSV rows = Parquet rows for every year (checked in the job)
        v
+--------------------------------------------------------------------------------------------------+
| 2. CONVERT AND CLEAN                                                                             |
|   - Open Payments CSV to Parquet, 31 of 91 columns kept; 2014 skipped (no NPI); 2015 columns     |
|     renamed                                                                                      |
|   - Part B: individual providers only, legacy units converted (J2505 x12, J9310 x10)             |
|   - ASP: flags read from the Notes text; spread = limit x 6/106                                  |
|   - S3 copy of analysis/: 242 objects, 41,384,501 bytes, equal to local                          |
+--------------------------------------------------------------------------------------------------+
        |
        |  class codes and Purple Book roles, matched to payers
        v
+--------------------------------------------------------------------------------------------------+
| 3. LOOKUPS                                                                                       |
|   - lookup_class_codes: 31 rows                                                                  |
|   - lookup_manufacturers: 153 maker x class rows (138 + 15 new from 2015-2018)                   |
+--------------------------------------------------------------------------------------------------+
        |
        |  keys: HCPCS, NPI, paying manufacturer
        v
+--------------------------------------------------------------------------------------------------+
| 4. JOINS                                                                                         |
|   - Part B to ASP on HCPCS code: 100% of rows, units and spend matched (2021-2024; 2022 is Q4    |
|     only)                                                                                        |
|   - Part B to Open Payments on NPI: 79.5% to 89.1% of class doctors have a payment row in the    |
|     same year (2020 lowest)                                                                      |
|   - Payments to drug classes by paying manufacturer: only 0.08% of 2024 payment rows name a      |
|     class drug                                                                                   |
+--------------------------------------------------------------------------------------------------+
        |
        |  built from the joins; keys unique, sensitivity columns never below main
        v
+--------------------------------------------------------------------------------------------------+
| 5. ANALYSIS TABLES                                                                               |
|   - doctor_class_year: 97,666 rows (13,292 doctors); payments_doctor_year: 98,365;               |
|     payments_doctor_class_year: 590,190                                                          |
|   - product_year: 181; class_year: 71; asp_quarterly: 9,627                                      |
+--------------------------------------------------------------------------------------------------+
        |
        |  tables feed the summaries
        v
+--------------------------------------------------------------------------------------------------+
| 6. EDA OUTPUTS                                                                                   |
|   - One-pager, figures, QA report: 22 checks pass, 0 fail; 30 tests pass                         |
+--------------------------------------------------------------------------------------------------+
        |
        |  same code, run on a cluster
        v
+--------------------------------------------------------------------------------------------------+
| 7. PLANNED SPARK RUN                                                                             |
|   - Milestone 2 (not yet run): same tables, multi-instance cluster vs timed single machine       |
+--------------------------------------------------------------------------------------------------+
        |
        |  tables feed the models
        v
+--------------------------------------------------------------------------------------------------+
| 8. DESIGNS (proposed, not estimated)                                                             |
|   - Design 1: difference-in-differences around biosimilar launches                               |
|   - Design 2: October 2022 IRA add-on change (exploratory)                                       |
+--------------------------------------------------------------------------------------------------+
```

| Number in the diagram | Source |
|---|---|
| 99,948 Part B class-code rows | `outputs/tables/01_data_inventory.csv` (sum of the twelve yearly pulls, 33 class codes) |
| 117,174,368 Open Payments rows | sum of the ten yearly row counts logged in `docs/eda_log.md` (2015: 11,572,091 to 2024: 15,498,687; 2020 is the smallest, 5,851,438) |
| 9,627 ASP rows; 2,256 Purple Book rows | `docs/eda_log.md` (2026-11-20 ASP entry; Purple Book structure entry) |
| 31 of 91 columns; CSV rows = Parquet rows | conversion logs; the job stops on a mismatch |
| 242 objects, 41,384,501 bytes | `docs/logs/s3_20261120.log` |
| 31 and 153 lookup rows | `docs/eda_log.md` (153 = 138 + 15) |
| 100% Part B to ASP | `outputs/qa_report_asp21_20261120.md`, `07_partb_to_asp_match_by_year.csv` |
| 79.5% to 89.1% NPI match | `05_op_summary_by_year.csv`, `op_year_report_<year>_20261120.csv` (2015 89.1%, 2016 88.2%, 2017 87.6%, 2018 87.1%, 2019 86.6%, 2020 79.5%, 2021 85.7%, 2022 87.7%, 2023 88.7%, 2024 88.2%) |
| 0.08% of 2024 rows name a class drug | `05_op_rows_naming_class_drugs.csv` |
| 97,666 / 13,292 / 98,365 / 590,190 / 181 / 71 | row counts of the `*_20261120_pb` tables and the unchanged `product_year`, `class_year` |
| 22 checks pass, 30 tests pass | `outputs/qa_report_20261120_pb.md`, `pytest` |

### How the industry pays for these drugs (illustration only)

**Every dollar figure in this diagram is hypothetical. None is a finding from the data.** Hypothetical example: the originator's average sales price (ASP) is $1,000 per unit and the biosimilar's is $700. It ignores coinsurance, sequestration, discounts and real purchase prices.

```text
 MANUFACTURER ----- sells the drug at a negotiated price ----> PRACTICE (buys and bills) ----- bills ----> MEDICARE (Part B)
      |                                                              ^                                         |
      |  payments to doctors (meals, speaking, consulting,           |                                         |
      |  research: public in Open Payments)                          +--- pays the payment limit --------------+
      +------------------------> DOCTOR (chooses the drug)

 Medicare payment limit per unit (all numbers hypothetical):
   Originator   ASP $1,000 (hypothetical) + 6% of its own ASP ($60, hypothetical)                    = $1,060 (hypothetical)
   Biosimilar   ASP   $700 (hypothetical) + 6% of the ORIGINATOR's ASP ($60, hypothetical)           =   $760 (hypothetical)
   Biosimilar   after Oct 2022 IRA, if it qualifies: ASP $700 (hypothetical) + 8% of the originator's ASP ($80, hypothetical) = $780 (hypothetical)

 If the practice bought at ASP (hypothetical): add-on over cost = $60 (originator), $60 (biosimilar, 6% rule), $80 (qualifying biosimilar, 8% rule), all hypothetical.
 The real acquisition cost is not in the data, so margins are inferred, not observed.
```

**Data.** Medicare Part B drug rows for six drug classes, **2013-2024** (2013 has no filgrastim rows, so filgrastim starts in 2014), individual doctors only (97,666 doctor-class-years, 13,292 doctors). Open Payments general payments for **2015-2024** (5.9 to 15.5 million rows per year). **2013 was not requested and 2014 was skipped because its file has no doctor NPI column.** The 2015 file uses older column names, mapped as: `Physician_NPI` to `Covered_Recipient_NPI`, `Physician_Profile_ID` to `Covered_Recipient_Profile_ID`, `Physician_Specialty` to `Covered_Recipient_Specialty_1`, drug name and NDC columns by pattern; the per-product indicator columns do not exist in 2015 and are null. 392 of the 11,572,091 payment rows in 2015 carry a date outside 2015 (source entry errors, left as is). ASP payment limits: **2021Q1-Q4 plus 2022Q4-2024Q4 (2022Q1-Q3 are absent)**; 2019 and 2020 ASP files are not loaded.

**Exposure window.** Exposure is prior-year payments, so it exists for outcome years **2016-2024** (2013-2015 are null by design, not zero). A biosimilar **launch year is defined here as the first year with at least 11 doctors billing the code** (11 is the Part B suppression floor); it is not the FDA licensure or market launch date. First launch years: filgrastim 2016, infliximab 2018, pegfilgrastim 2018, bevacizumab 2020, rituximab 2020, trastuzumab 2020. Outcome years before launch with exposure: bevacizumab 4, rituximab 4, trastuzumab 4, infliximab 2, pegfilgrastim 2, filgrastim 0 (counted from `doctor_class_year_20261120_pb`; the `launch_year_class_summary_20261120.csv` columns were written before the 2016-2018 load and show the older windows).

**Core classes for Design 1: bevacizumab and rituximab.** Trastuzumab, filgrastim, infliximab and pegfilgrastim are descriptive only (trastuzumab has only 41 doctors in 2024; infliximab, pegfilgrastim and filgrastim launched in 2016-2018 with 2, 2 and 0 pre-launch outcome years). This choice was made on 2026-11-20 after seeing the launch and exposure tables (see the skeptic section).

**How payers are linked to drug classes.** We use the FDA Purple Book (October 2026 file). Its "applicant" is the **license holder**, which is not always the company that pays doctors. Rule: a payer counts for a class side (originator or biosimilar) if its name equals a license holder or it is in the **same corporate family** (Pfizer, Janssen, Genentech USA, Celltrion, Accord Healthcare, Lupin entities). Commercial partners (Organon, Merck, Teva, Coherus, Mylan) are flagged and appear only in sensitivity columns (`*_incl_partners`), never in the main exposure. **Exposure is manufacturer-level and coarse**: companies such as Pfizer, Janssen and Amgen also pay doctors for unrelated products.

**Amgen.** Originator maker in filgrastim (Neupogen) and pegfilgrastim (Neulasta); biosimilar maker in bevacizumab, infliximab, rituximab and trastuzumab; never both within one class. Identifying Amgen as the filgrastim originator moved doctor-years with prior-year originator-maker payments in filgrastim from 0.6% to 49.1%. In rituximab it fell from 48.8% to 42.2% once unrelated entities (Celgene, Roche AG, Chugai) were dropped. (All shares here are the **share of doctor-class-year rows with prior-year originator-maker payments above $0**, from `doctor_class_year_20261120_pb`, rows where the previous Open Payments year is loaded. The before/after figures (0.6% to 49.1% and 48.8% to 42.2%) are for outcome years 2020-2024 only, the only years the provisional table covers; on the new table they are unchanged. The 2016-2024 figures (55.7% in filgrastim, 3,832 of 6,883 rows; 55.4% in rituximab, 5,901 of 10,648 rows) are a **different window** and are not comparable with the 2020-2024 figures. Row shares also differ from doctor shares: for 2020-2024, 686 of 1,197 filgrastim doctors (57.3%) had a payment above $0 in at least one year.) Roles are applied to every year (time-invariant), so the main exposure uses the originator side only.

**Biosimilar uptake differs by class (2024 unit share).** Filgrastim 0.94, pegfilgrastim 0.89 (prices low confidence), trastuzumab 0.73 (41 doctors), bevacizumab 0.72, rituximab 0.44, infliximab 0.065. The average doctor can differ: bevacizumab 0.135 per doctor vs 0.72 by units, so a few high-volume doctors dominate.

**Payments are widespread but rarely name the drug.** 79.5% (2020) to 89.1% (2015) of class doctors had a payment row each year, 2015-2024 (88.2% in 2024; the earlier 2019-2024 range was 79.5% to 88.7%). Only 0.08% of 2024 payment rows name a class drug. Between 44% and 62% of covered doctor-class-years (outcome years 2016-2024) have $0 from the originator's side (44.1% infliximab to 62.1% bevacizumab; filgrastim 44.3%, pegfilgrastim 48.7%, rituximab 44.6%, trastuzumab 50.2%). Restricted to 2020-2024 the range is the earlier 48% to 68% (47.8% infliximab to 67.8% trastuzumab; filgrastim 50.9%). A $0 means **no recorded payment**: a doctor with no Open Payments row is coded 0, not missing (see the skeptic table), and this is not comparable for nurse practitioners and physician assistants before 2021.

**Payment groups vs biosimilar share.** Within each class, comparing doctors in the top and bottom quartile of nonzero prior-year originator-side payments (zero-payment doctors shown separately; 48% to 68% of doctor-years are zero in 2020-2024 and 44% to 62% in 2016-2024), unit-weighted biosimilar share in 2024 is lower for the top group in bevacizumab (0.69 vs 0.80), infliximab (0.03 vs 0.05) and pegfilgrastim (0.93 vs 0.97), about equal in rituximab (0.41 vs 0.39) and higher in filgrastim (0.99 vs 0.91). In 2020 the top group was clearly higher only in bevacizumab (filgrastim equal). These 2020 and 2024 values were recomputed from the 2016-2024 table (`doctor_class_year_20261120_pb`) and are identical (36 of 36 class-year-group values; `onepager_paragraph_numbers_old_vs_new_20261120.csv`). There is no consistent direction across classes or years, trastuzumab has 7 doctors per group in 2024, and we do not read this as support for or against H3. The same comparison for 2016-2024 is in `10_within_class_payment_comparison_20261120.csv` and the `_20261120` figures: for bevacizumab, rituximab and trastuzumab the biosimilar share is 0 in every payment group in 2016-2018, and 0 or about 0 in 2019.

## What the new years show (descriptive)

Share of class doctors with nonzero prior-year payments from the originator's side, by outcome year (full counts of doctors and class rows: `exposure_by_class_year_20261120.csv`):

| Class | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 |
|---|---|---|---|---|---|---|---|---|---|
| Bevacizumab | .499 | .407 | .378 | .369 | .318 | .164 | .271 | .507 | .505 |
| Filgrastim | .651 | .612 | .594 | .572 | .558 | .438 | .429 | .558 | .473 |
| Infliximab | .629 | .649 | .585 | .567 | .553 | .449 | .514 | .563 | .529 |
| Pegfilgrastim | .591 | .581 | .575 | .541 | .511 | .418 | .353 | .426 | .389 |
| Rituximab | .734 | .641 | .614 | .572 | .575 | .364 | .314 | .401 | .439 |
| Trastuzumab | .647 | .589 | .525 | .486 | .412 | .212 | .162 | .455 | .634 |

- **(a) Pre-period has no outcome variation.** Bevacizumab and rituximab have four outcome years before launch (2016-2019) with exposure, but the biosimilar share is zero in every payment group in those years, so there is nothing to compare before launch.
- **(b) 2021 exposure reflects the 2020 COVID-shaped payment dip.** Outcome 2021 uses 2020 payments (all 12 months present; April at 22% of the 2019/2021 average). A two-year trailing window and a drop-2021 sensitivity are planned.
- **(c) The share of doctors with prior-year payments declines from 2016 to 2020, before COVID affects the exposure measure,** in every class between those two years (not strictly every year: infliximab rises in 2017; for example rituximab .734 to .575, bevacizumab .499 to .318). The cause is not explained by these data.
- **(d) Amgen's biosimilar-side role is time-invariant,** so the main exposure uses the originator side only. For example, Amgen payments in 2015 count as biosimilar-side for bevacizumab although its biosimilar was licensed in 2017.

**Prices and panel.** Biosimilar limits for infliximab, rituximab and bevacizumab sit mostly below the originator by 2024; pegfilgrastim is excluded from Design 2. 3,059 doctor-class pairs (2,665 doctors) have at least 2 pre-2022 and 2 post-2022 years; trastuzumab has 14.

**Data quality.** All keys unique; unit totals match raw Part B; Part B-ASP match 100% (2022-2024); sensitivity columns never fall below the main ones. Vaccines are 48% of drug rows and organizations 26% in the 2024 full file, so the filters matter. The 2020 Open Payments file has about half the rows of 2021 because of a COVID-shaped dip (all 12 months present; January-February normal, April at 22% of the 2019/2021 average, partial recovery), not truncation; it lowers the 2020 payment match rate to 79.5%. The class doctor count falls from 6,100 (2013) to 4,407 (2024), but 2013 has no filgrastim rows (6,590 in 2014, so -33% to 2024), and exits cluster at the 11-beneficiary suppression threshold (78-80% of recent leavers had all rows under 20 beneficiaries vs 36-38% of stayers); the fall mixes suppression with lower volume per doctor and cannot be read as exit.

## How a skeptic would attack this

| Weakness | Why it matters | What we did or will do |
|---|---|---|
| Exposure is manufacturer-level and coarse | Only 0.08% of 2024 payment rows name a class drug; Pfizer, Janssen and Amgen pay for many unrelated products, so exposure measures a company relationship, not promotion of one drug | Link by paying manufacturer through the Purple Book; report the limit; no drug-level claim |
| Association is not causation | Manufacturers may target doctors who already prescribe more of their drug, so payments can follow prescribing | Baseline exposure measured before launch; yearly prior-year version only as robustness; all results worded as associations |
| Manufacturer matching rules are judgment calls | Purple Book applicant is the license holder, not necessarily the payer; the family list and the exclusion of Fresenius USA and Samsung Medison are choices; roles are time-invariant | Owner decision 2026-11-18 on the family rule; partners (Organon, Merck, Teva, Coherus, Mylan) flagged `partner_added` and only in `*_incl_partners` columns; a sensitivity run with partners included is planned |
| NPI match is 79.5% to 89% and doctors with no recorded payment are not assumed random | A class doctor with no Open Payments row may differ by specialty or setting; 2020 is lowest (79.5%). In `doctor_class_year` such a doctor is coded **$0, not null**, in every outcome year where the previous Open Payments year is loaded (2016-2024: 8,609 of 8,609 such class rows are 0.0); null appears only for 2013-2015 | Match rate reported per year and class. By specialty (`07_unmatched_doctors_by_specialty.csv`, no recorded payment / class doctors): **2020** ophthalmology 449 / 2,081 (21.6%), hematology-oncology 177 / 1,424 (12.4%), rheumatology 130 / 949 (13.7%), medical oncology 98 / 500 (19.6%), gastroenterology 67 / 268 (25.0%), nurse practitioners 121 / 122 (99.2%), physician assistants 31 / 31 (100%); **2024** ophthalmology 200 / 1,726 (11.6%), hematology-oncology 72 / 870 (8.3%), rheumatology 100 / 818 (12.2%), nurse practitioners 32 / 211 (15.2%), physician assistants 12 / 48 (25.0%). Ophthalmology is 38.2% of all doctors with no recorded payment in 2020 and 38.3% in 2024. 2020's gap is also fewer payments per doctor (74.1% of them were paid in 2019 or 2021). The by-specialty table covers 2019-2024; the non-physician table below extends the NP/PA view to 2016-2018 |
| Payments to nurse practitioners and physician assistants may not be in Open Payments before program year 2021 (**to verify against the CMS Open Payments documentation**) | If so, a $0 for an NP or PA before 2021 means "not reported", not "no payment", and is not comparable with a $0 for a physician. In the data, 100% of NPs and PAs have no payment row in every year 2016-2019 and 152 of 153 in 2020, then 12% to 25% from 2021 (table below). This is consistent with that reading but does not prove it. Outcome years 2016-2021 use these payments (2021 uses 2020) | **Proposed, pending the CMS coverage check: the primary Design 1 sample is physicians only (NPs, PAs and certified clinical nurse specialists excluded; optometry kept and reported separately), and NPs and PAs are analysed separately.** The physicians-only filter removes 0.7% of bevacizumab and 2.8% of rituximab doctors (Sample table) |
| Heavy-tailed payments | Single payments are not extreme but per-doctor exposure is concentrated: originator-side payments to class doctors have a largest single amount of $140,441 (2021) and the ten largest are 0.8% to 3.8% of a year's originator-side total (`op_top10_originator_side_payments_by_year_20261120.csv`), yet the dollars above the 99th percentile of per-doctor exposure are 0.1% to 75.1% of class-year dollars (median 39.1%; 33.6% in bevacizumab and rituximab), and one doctor holds up to 77% of trastuzumab's class-year dollars (23% rituximab, 15% bevacizumab). Means in dollars are therefore sensitive to a few doctors; the share above $0, class-doctor counts and quartile membership are not (winsorizing at the 99th percentile changes no share above $0 and caps at most 28 doctors per class-year) | **Planned robustness check (not run on models): winsorize per-doctor exposure at the 99th percentile within class-year, and also use log(1+$) and top-quartile exposure**, and report the headline means with and without winsorizing. The largest 2022 payment in the file ($253M) is a BioNTech SE royalty to a teaching hospital and does not reach any class doctor; the Pfizer-family 2022 total ($269.8M) is dominated by "Acquisitions" payments to physicians who are not class doctors, so neither enters any exposure column |
| Part B coverage | Excludes hospital-billed claims, hides counts under 11 beneficiaries, fee-for-service only | Stated as a limit; the 11 floor is part of the launch definition; no claim about Medicare Advantage or hospitals |
| Panel shrink and survivorship | 66.8% of the 13,292 doctors are gone by 2024; exits cluster at the suppression floor; 2013 has no filgrastim rows | Fall read as suppression plus lower volume, not as exit; a fixed panel of doctors with at least 2 outcome years before and 2 from launch on is proposed, but **the panel rule is not final until the Sample counts are reviewed**: it keeps only 37% of bevacizumab, 20% of rituximab and 7% of trastuzumab class doctors |
| Launch is a threshold, not the real launch date | First year with at least 11 doctors billing can lag the true launch; licensure is not US launch | Definition stated; gap to licensure year reported in `launch_year_by_code_20261120.csv` |
| No acquisition costs; ASP lag; ASP gaps | Margins are inferred from the payment limit; ASP is a lagged average; 2022Q1-Q3 are missing and 2019-2020 are not loaded | Spread defined as limit x 6/106 and labelled inferred; Design 2 stays exploratory; 2022 shown separately |
| Data timing problems | 2020 payments are COVID-shaped and feed outcome 2021; 2013-2014 payments are missing; the 2015 file was renamed on load; 392 impossible 2015 payment dates | Drop-2021 and two-year-window sensitivity planned; 2015 mapping documented and tested; bad dates left as they are and counted |
| Choices made after seeing the data | Core classes, the 11-doctor threshold and the top-quartile rule were fixed after looking at the tables, which can bias a specification | Dates in `docs/eda_log.md`: family rule 2026-11-18; top group requires payment above $0, 2026-11-18; core classes bevacizumab and rituximab, 2026-11-20. Plan: fix the primary specification before the models are run and report every specification tried |
| Bugs found and fixed | The payment-group labelling bug reversed a pattern; two Purple Book comparison slips; a quantile bug; one tied payment-type label was arbitrary | Each logged with its date in `docs/eda_log.md`: top-quartile label bug (everyone labelled "top" when the 75th percentile was $0), 2026-11-18; Purple Book comparison label bug (`originator_maker` compared with `originator`, so every agreement showed as different; labels normalised, first-run outputs moved to `outputs/tables/_prev_20261118/pb_run1/`), 2026-11-18; Granix pattern slip (an unanchored pattern pulled a non-class product into the August 2020 vs October 2026 Purple Book comparison), 2026-11-20; tie label, 2026-11-20 (tie-break key added to the builder, not yet rebuilt). Old files kept in `outputs/tables/_prev_20261118/`; log entries are the audit trail |
| Data versions differ | Files were refreshed on different dates | See the refresh table below |
| Wording | Payments are legal disclosures, not evidence of misconduct | No wrongdoing implied, no causal language, no doctor-level identifiers in any output (every CSV scanned before commit) |

**Refresh dates by source.**

| Source | Refresh or download date |
|---|---|
| Open Payments 2015 | file-name tag `P01202023` (2023-01-20) |
| Open Payments 2016 | file-name tag `P01182024` (2024-01-18) |
| Open Payments 2017 and 2018 | file-name tag `P01302025_01212025` (2025-01-30; file date 2025-01-21) |
| Open Payments 2019-2024 | file-name tag `P06302026_06032026` for all six years (tag read as MMDDYYYY: 2026-06-30, with 06032026 as the second date); downloaded 2026-11-17 and 2026-11-18 |
| Part B class-code pulls (API) | downloaded 2026-11-17 |
| ASP 2021Q1-Q4 | "updated" tag in the file names (read as MMDDYY): Jan 2021 2021-11-23, Apr 2021 2022-03-01, Jul 2021 2022-06-02, Oct 2021 2022-06-02 (the server's last-modified for the October file was 2022-06-09); downloaded 2026-11-20 |
| ASP 2022Q4-2024Q4 | "updated" tag in the file names (read as MMDDYY): Oct 2022 2023-06-22, Jan 2023 2023-12-06, Apr 2023 2024-02-23, Jul 2023 2024-06-05, Oct 2023 2024-10-10, Jan 2024 2024-12-05, Apr 2024 2025-03-07, Jul 2024 2025-05-27, Oct 2024 2025-05-27; downloaded 2026-11-17. These are later revisions, not the original release dates |
| Purple Book | October 2026 file, downloaded 2026-11-18 |

**Non-physician clinicians among class doctors** (`outputs/tables/nonphysician_share_by_year_20261120.csv`; nurse practitioners, physician assistants and one other type, certified clinical nurse specialists; "no payment row" = absent from Open Payments that year):

| Year | Class doctors | NPs + PAs + other non-physician | Share of class doctors | No payment row (non-physician) | No payment row (all other types) |
|---|---|---|---|---|---|
| 2016 | 6,321 | 106 | 1.7% | 100% | 10.3% |
| 2017 | 6,288 | 114 | 1.8% | 100% | 10.8% |
| 2018 | 6,143 | 121 | 2.0% | 100% | 11.2% |
| 2019 | 6,113 | 138 | 2.3% | 100% | 11.4% |
| 2020 | 5,715 | 153 | 2.7% | 99.3% | 18.4% |
| 2021 | 5,325 | 190 | 3.6% | 17.4% | 14.2% |
| 2022 | 5,124 | 204 | 4.0% | 12.3% | 12.3% |
| 2023 | 4,738 | 227 | 4.8% | 13.7% | 11.2% |
| 2024 | 4,407 | 260 | 5.9% | 16.9% | 11.5% |

Nurse practitioners alone: 84 (2016), 111 (2019), 153 (2021), 211 (2024). Physician assistants alone: 21, 27, 37, 48. Optometry is counted with the other types (treated as physician-side; whether optometrists were covered earlier is also to verify). The by-specialty table's own 2019-2024 counts agree with this table.

**What the data can support:** associations, described descriptively.

## Economic framework

Four descriptive market-structure questions follow from how the drugs are paid for (see the illustration above). All are descriptive; none is a test, and none supports a causal reading. **Definitions below were written in this build** (they were stated in one line each in the request): concentration is measured across manufacturer families (and, for comparison, across brands), and "payments after entry" is the originator maker's payments per class doctor by **payment year** 2015-2024, physicians only, relative to the launch year (launch year = first year with at least 11 doctors billing a biosimilar; 2020 for bevacizumab, rituximab and trastuzumab, 2018 for infliximab and pegfilgrastim, 2016 for filgrastim).

### MARKET-STRUCTURE PREDICTIONS

| Question | Measure | Data | Status |
|---|---|---|---|
| Does the originator's maker raise payments to class doctors after biosimilar entry? | Item 5b: originator-maker payments per class doctor by **payment year** 2015-2024, **physicians only** (NPs, PAs and certified clinical nurse specialists excluded) and, for comparison, all class doctors: mean $ (zeros included), median $, share above $0, median among paid; launch year and event time (payment year minus launch year). `11_originator_maker_payments_by_payment_year_20261120.csv`. The earlier outcome-year, all-doctor version `11_originator_maker_payments_by_class_year_20261120.csv` is kept | Open Payments 2015-2024; class doctors = doctors billing the class in the same year (Part B); a doctor with no payment row counts as $0; manufacturer-level, coarse | built |
| How concentrated is each class? | Item 5a: Herfindahl-Hirschman index (HHI, sum of squared shares x 10,000; 10,000 = one seller) of units and of spend, per class-year 2013-2024, at **manufacturer-family level** (Purple Book family rule: the originator maker and each biosimilar maker as one entity): `11_concentration_hhi_manufacturer_family_by_class_year_20261120.csv`; **brand-level** table kept: `11_concentration_hhi_by_class_year_20261120.csv`; code-to-entity map `11_code_to_manufacturer_family_20261120.csv` | Part B class pulls 2013-2024 (individual providers; legacy and current originator codes are one brand); entity = current Purple Book license holder applied to every year | built |
| Does the originator cut price after entry? | Medicare allowed amount per billing unit, units-weighted, originator vs biosimilar (pooled and by Q-code), per class and year, 2013-2024. `12_allowed_per_unit_by_class_year_20261120.csv`, `12_allowed_per_unit_by_code_20261120.csv`. **Allowed amount is what Medicare pays (ASP plus add-on, lagged), not what the practice pays** | Part B class pulls: `Avg_Mdcr_Alowd_Amt` x `Tot_Srvcs` / converted units (columns kept in `raw/partb_api`; dropped from the analysis tables, which keep only the product `spend_estimate`) | built |
| Does the biosimilar payment limit fall as the originator's ASP erodes? | Originator payment limit and each biosimilar limit per quarter and billing unit, and the ratio biosimilar / originator, by class. `13_asp_trajectory_by_code_quarter_20261120.csv` | `asp_quarterly_20261120_pb`: 2021Q1-Q4 and 2022Q4-2024Q4 only | partial (2022Q1-Q3 missing; the 2019-2020 files are pending) |
| Bundling and contract terms | not measured | no data on contracts, rebates or bundles | not testable |

Figures: `11_concentration_hhi_family_vs_brand_20261120.png`, `12_allowed_per_unit_by_class_20261120.png`, `13_asp_trajectory_core_20261120.png` (bevacizumab, rituximab) and `13_asp_trajectory_descriptive_20261120.png` (trastuzumab, infliximab, filgrastim, pegfilgrastim; pegfilgrastim prices are low confidence).

**Reading 1: originator-maker payments around entry (5b), by payment year, physicians only.** Launch year is 2020 for bevacizumab and rituximab (so payment year 2019 is the last pre-entry year). Bevacizumab: share of class doctors with a payment above $0 was 0.520 (2015), 0.416 (2016), 0.328 (2019), 0.180 (2020), 0.264 (2021), 0.515 (2022), 0.506 (2023), 0.467 (2024); mean per class doctor, zeros included, $607 (2015), $764 (2018), $610 (2019), $161 (2020), $607 (2022), $368 (2024). Rituximab: share above $0 0.739 (2015), 0.564 (2019), 0.368 (2020), 0.357 (2021), 0.406 (2022), 0.401 (2024); mean $782 (2015), $358 (2019), $107 (2020), $45 (2024). **The decline predates launch**: in both classes the share paid fell every year from 2015 to 2019 (bevacizumab 0.520 to 0.328, rituximab 0.739 to 0.564) and rituximab's mean fell from $782 to $358 before entry. After entry, rituximab shows no recovery (share 0.357 to 0.406 in 2021-2024, all below 2019), while bevacizumab's share returns to about its 2015 level in 2022-2024 (0.467 to 0.515, above 2019) with mean dollars at or below 2019's ($607 in 2022, $368 in 2024); 2020 and 2021 are low in both classes (2020 is the COVID-shaped payment year). The pattern is therefore not a rise after entry in rituximab, and mixed in bevacizumab. **The panel is shrinking**: physician class doctors fall from 2,689 (2019) to 2,004 (2024) in bevacizumab and from 1,458 to 676 in rituximab, so totals fall for that reason alone; the mean and the share paid are the comparable measures, and they describe a changing set of doctors. **NPs and PAs are coded $0 before 2021** (no payment row is read as $0, and their payments may not be reported before 2021, to verify); the physicians-only columns remove them, and the all-clinician columns in the CSV differ from them by at most 0.011 in the share paid and $7.46 in the mean for bevacizumab and rituximab (non-physician clinicians are 1.7% to 5.9% of all class doctors). The measure is manufacturer-level and says nothing about why payments changed. **Descriptive note, Amgen 2024 (cause not established; exposure tables stop at 2023 payments).** For filgrastim and pegfilgrastim, where Amgen is the originator maker, the share of class doctors paid by Amgen falls from 0.463 and 0.399 in 2023 to 0.058 and 0.061 in 2024. In the loaded 2024 file Amgen paid 31 of 438 filgrastim billers and 44 of 735 pegfilgrastim billers (2023: 219 of 471 and 396 of 995) and 2,091 class NPIs overall (2023: 3,209), yet Amgen's file-wide payments rose (474,864 rows, 118,927 recipients, $44.9M in 2024 against 376,215 rows, 101,041 recipients, $26.8M in 2023). There is one Amgen name and one maker ID in 2022-2024, the lookup covers it, and only 0.33% of 2024 rows lack an NPI, so this is not an ID or NPI problem; Genentech and Janssen shares paid to class doctors do not fall in 2024. **Hypothesis only, not tested:** the fall may fit an entry response in which the originator maker moves payments away from classes where biosimilars have taken most units (2024 biosimilar unit share: filgrastim 0.94, pegfilgrastim 0.89). Note that this would be a reduction, the opposite sign to the literal wording of the first question in the table above (a rise after entry); other explanations (a change in whom Amgen pays, in programs, or in the file) are equally possible. Outcome years 2016-2024 use payments only through 2023, so no exposure table is affected.

**Reading 2: concentration (5a).** At **manufacturer-family level** the HHI equals the **brand-level** HHI in every class-year (largest difference 1.8e-12) because under the Purple Book family rule no maker owns two brands in a class (the only multi-code entities are the legacy and current codes of one originator brand: Rituxan J9310/J9312 and Neulasta J2505/J2506). The comparison therefore does not show higher concentration at maker level; it shows the same figures. Entities are current Purple Book license holders applied to every year (for example Biocon for Fulphila and Accord for Udenyca, which had other owners earlier), and commercial partners are not merged. Every class has one seller (HHI 10,000) before entry, except filgrastim, which had two by 2016 (HHI 9,943 in 2015, 5,430 in 2016). After entry the HHI falls: bevacizumab 9,902 (2019), 5,592 (2020), 2,274 (2024); rituximab 10,000 (2019), 8,430 (2020), 3,933 (2024); trastuzumab 10,000 (2019), 5,159 (2020), 3,366 (2024); pegfilgrastim 2,069 in 2024; filgrastim 3,527 in 2024. Infliximab stays concentrated (8,875 in 2019, 8,776 in 2024; the originator keeps 93.5% of units).

**Reading 3: allowed amount per unit.** Originator allowed amounts rose every year to the year before entry in bevacizumab ($62.12 in 2013 to $78.54 in 2019), rituximab ($65.80 to $92.04) and trastuzumab ($76.03 to $103.81), then fell: bevacizumab $65.67 (2022) and $69.30 (2024), rituximab $75.61 (2024), trastuzumab $77.94 (2024). Infliximab peaked in 2017 ($82.28) and was $31.05 in 2024; pegfilgrastim fell from $371.99 (2018) to $65.85 (2024) (low-confidence prices); filgrastim was flat at $0.92 to $0.99. Pooled biosimilar allowed amounts per unit as a share of the originator's in 2024: bevacizumab 0.71 (0.60 in 2022; the pooled figure rose in 2024 as the mix moved toward higher-priced codes), rituximab 0.42, trastuzumab 0.54, infliximab 0.87, filgrastim 0.36, pegfilgrastim 2.96. The originator's allowed amount fell after the entry year in five of six classes, and in rituximab and trastuzumab the fall began the year of entry after a long rise; this is a description of timing, not a statement about why prices moved. Allowed amounts lag ASP and include the add-on.

**Reading 4: ASP trajectories (partial).** Originator limit per unit, 2021Q1 to 2024Q4: bevacizumab $75.75 to $72.70 (between $69.72 and $74.16 from 2022Q4), rituximab $91.84 to $77.31, trastuzumab $100.49 to $77.94, infliximab $44.90 to $32.22, filgrastim $0.94 to $1.00, pegfilgrastim $256.62 to $31.14. Biosimilar limits relative to the originator's fell over the same quarters in bevacizumab (code Q5107 0.75 to 0.37; Q5118 0.79 to 0.32), rituximab (Q5115 0.75 to 0.43; Q5119 0.73 to 0.29), trastuzumab (Q5116 0.74 to 0.25; Q5117 0.72 to 0.31) and infliximab (Q5103 0.96 to 0.42; Q5121 1.15 to 0.66), while the originator's own limit moved much less in bevacizumab, rituximab and trastuzumab. Biosimilar limits therefore fell more than the originator's in those classes, so the data do not show the biosimilar limit following the originator's erosion one for one. By rule a biosimilar's limit includes an add-on equal to a share of the originator's ASP, which ties the two mechanically. Pegfilgrastim biosimilar limits sit at 3.1 to 9.8 times the originator's in 2024Q4 (low-confidence prices, the originator limit having fallen to $31.14). Two biosimilar limits are AMP-based (hollow markers). **The Notes text for J2505 and J2506 is empty in all 13 quarters (2021Q1-Q4, 2022Q4-2024Q4) in our table and in the raw files, and no AMP-based, 8% or "lesser of" flag is set, so no flag explains the originator's limit changes (including the $31.14 in 2024Q4 and the jump to $109.75 in 2024Q2). Pegfilgrastim therefore stays descriptive only and low confidence: it is excluded from Design 2 treatment and intensity, and the unit check found no conversion error.** The quarters 2022Q1-Q3 are not loaded and the 2019-2020 files are pending, so the pre-entry quarters of the core classes (launch 2020) are not yet visible.

## Sample for Design 1 (proposed; counts from `doctor_class_year_20261120_pb`)

Window: outcome years 2016-2024 (rows with prior-year payments available). Launch year L = first year with at least 11 doctors billing a biosimilar code: 2020 for all three classes. Counts are in `outputs/tables/sample_filters_20261120.csv`. "Doctor-class-year rows" are billing rows in the window. A doctor is dropped by (b) if any of their rows in the class is a non-physician type. Optometry stays on the physician side (to verify) and is shown on its own line. Trastuzumab is for reference only.

| Class | Filter | Doctors | Doctor-class-year rows | Share of (a): doctors | Share of (a): rows |
|---|---|---|---|---|---|
| Bevacizumab | (a) all class doctors with a billing row | 4,886 | 21,719 | 100% | 100% |
| | (b) physicians only | 4,853 | 21,670 | 99.3% | 99.8% |
| | (b) of which optometry | 2 | 7 | | |
| | (c) at least 2 outcome years before L and 2 from L on | 1,825 | 14,075 | 37.4% | 64.8% |
| | (d) both (b) and (c) | 1,825 | 14,075 | 37.4% | 64.8% |
| Rituximab | (a) all class doctors with a billing row | 3,297 | 10,648 | 100% | 100% |
| | (b) physicians only | 3,205 | 10,474 | 97.2% | 98.4% |
| | (b) of which optometry | 0 | 0 | | |
| | (c) at least 2 outcome years before L and 2 from L on | 675 | 4,656 | 20.5% | 43.7% |
| | (d) both (b) and (c) | 674 | 4,652 | 20.4% | 43.7% |
| Trastuzumab (reference) | (a) all class doctors with a billing row | 843 | 1,818 | 100% | 100% |
| | (b) physicians only | 840 | 1,814 | 99.6% | 99.8% |
| | (c) at least 2 outcome years before L and 2 from L on | 61 | 350 | 7.2% | 19.3% |
| | (d) both (b) and (c) | 61 | 350 | 7.2% | 19.3% |

- **Post** here means t at or after L, as in Post_ct. With post = t strictly after L, filter (d) keeps 1,616 bevacizumab doctors (33.1%), 547 rituximab (16.6%) and 43 trastuzumab (5.1%).
- **Physicians only is a small cut; the panel rule is the large one.** Non-physician clinicians are 33 bevacizumab, 92 rituximab and 3 trastuzumab doctors (0.7%, 2.8%, 0.4% of (a)).
- **The panel rule is not final** until these counts are reviewed. It keeps survivors only (doctors who bill the class in at least four of the nine outcome years), so the sample is not the full population of class doctors.
- Pre-launch outcome years are 2016-2019 and the biosimilar share is zero in every group in them.

## PLANNED MODELS (PROPOSED, NOT YET ESTIMATED)

Nothing below has been run or estimated. Milestone 1 is descriptive only.

```text
Design 1 baseline (continuous-exposure difference-in-differences)

    Y_ict  =  β · ( Post_ct × E_ic )  +  α_ic  +  λ_ct  +  ε_ict

Design 1 event study

    Y_ict  =  Σ_{k ≠ −1}  β_k · ( 1[ t − L_c = k ] × E_ic )  +  α_ic  +  λ_ct  +  ε_ict

Design 2 (exploratory)

    Y_ict  =  β · ( Post2022_t × A_c )  +  α_ic  +  λ_t  +  ε_ict
```

| Symbol | Meaning |
|---|---|
| i, c, t | doctor, drug class, year |
| Y_ict | doctor i's unit-weighted biosimilar share in class c, year t (robustness: any biosimilar use, 0/1) |
| L_c | launch year of class c's first biosimilar (first year with at least 11 doctors billing) |
| Post_ct | 1 if t ≥ L_c |
| E_ic | exposure: payments from the originator's maker in the year before launch (log(1+$), or top quartile vs none) |
| α_ic | doctor-by-class fixed effects |
| λ_ct | class-by-year fixed effects (Design 2: λ_t, year fixed effects) |
| β | effect of exposure on the change in biosimilar share after launch (an association unless the assumption below holds) |
| β_k | the same, by years relative to launch |
| A_c | how much class c's biosimilars gained from the 8% add-on (intensity, `04_design2_intensity_by_class.csv`) |
| Post2022_t | 1 from October 2022 onward |
| ε_ict | error term |

**Estimation set-up.** Standard errors clustered by doctor (NPI). **Primary sample (proposed, pending the CMS coverage check): physicians only; NPs and PAs analysed separately.** Fixed panel of doctors with at least 2 outcome years before and after launch (rule **not final until the Sample counts above are reviewed**). Classes: bevacizumab and rituximab.

**Identification assumption in plain language:** without the launch, high- and low-exposure doctors would have changed their biosimilar share in parallel.

**Design choices.**

- (a) The baseline uses the pre-launch exposure, because yearly prior-year payments could respond to prescribing (reverse causality); the yearly version is a robustness check.
- (b) The pre-period outcome is zero for every group, so the event-study pre-coefficients are mechanically zero and the pre-trend check is weak.
- (c) Outcome 2021 uses 2020 payments, so run drop-2021 and two-year trailing-window versions.
- (d) Results are associations, not causal effects.
- (e) The primary sample is physicians only and NPs, PAs and other non-physician clinicians are analysed separately, because their payments may not be reported before 2021 (**proposed, pending the CMS coverage check**). The all-clinician run is the sensitivity.
- Design 2 is exploratory. Part B is annual, so 2022 is a mixed year: drop it or show it separately.

**Notes on the baseline equation (observations from the data; nothing estimated).**

- **Both core classes launch in 2020**, so Post_ct = 1 for t ≥ 2020 in both and is absorbed by the class-by-year effects λ_ct. β is identified only from the exposure gradient E_ic after launch; there is no staggered launch timing.
- **The outcome is zero in every group before launch**, so α_ic is close to zero for every doctor and the parallel-trends assumption cannot be checked before launch. In practice β compares post-launch uptake across pre-launch exposure levels (a dose-response with class-by-year controls), not a change relative to a visible pre-trend. Read β as an association.
- **The launch year is a threshold** (at least 11 doctors billing), so the launch year itself is partly pre-launch; Post_ct = 1 at t = L follows the definition above, and the strict version (post = t > L) is a robustness run.
- **Launch coincides with 2020.** The baseline E_ic uses 2019 payments (before the COVID-shaped dip), so it is not affected; the yearly prior-year version is (see design choice (c)).
- **Y_ict needs billing in the class that year**, so the panel rule conditions on staying in Part B (survivors only).

**Limits.** Part B excludes hospital-billed claims and suppresses small cells. See `outputs/qa_report_20261118_pb.md` and `docs/DATA_DICTIONARY.md`.
