# Feasibility log (started 2026-11-17)
Machine: ip-172-31-34-217, user ubuntu. Spark local[*] only.

## Step 0: resources
- `df -h ~`: 96G total, 73G free (>= 40G threshold, OK)
- `free -g`: 7 GB total, ~5 GB available, no swap, 2 cores
- java: openjdk 21; pyspark NOT in ~/venv (to check Spark 4.3.0 python in ~/spark-4.3.0-bin-hadoop3)

## Task 1: Open Payments 2024 general payments header
Cmd: `curl -L -r 0-8000 <OP_DTL_GNRL_PGYR2024 url>` -> HTTP 206, ok.
- Total size (Content-Range): 8,970,316,799 bytes (~8.97 GB). 91 columns.
- NPI column: YES, `Covered_Recipient_NPI` (col 6). Profile ID: `Covered_Recipient_Profile_ID` (col 5).
- Specialty: Covered_Recipient_Specialty_1..6 (also Primary_Type_1..6). State: Recipient_State; Zip: Recipient_Zip_Code.
- Drug/biological name: `Name_of_Drug_or_Biological_or_Device_or_Medical_Supply_1..5` (NOT the older name `Name_of_Associated_Covered_Drug_or_Biological1`; the 2024 schema renamed it). Type flag: `Indicate_Drug_or_Biological_or_Device_or_Medical_Supply_1..5`. NDC: `Associated_Drug_or_Biological_NDC_1..5`.
- Manufacturer: `Submitting_Applicable_Manufacturer_or_Applicable_GPO_Name`, `Applicable_Manufacturer_or_Applicable_GPO_Making_Payment_ID/_Name/_State/_Country`.
- Payment: Total_Amount_of_Payment_USDollars, Number_of_Payments_Included_in_Total_Amount, Nature_of_Payment_or_Transfer_of_Value, Form_of_Payment_or_Transfer_of_Value, Date_of_Payment, Program_Year.
- Contextual_Information: YES (col 54).
- Also present: names and street address columns (personal data; drop in any analysis table).

## Task 1b: Covered Recipient Profile Supplement header
Cmd: `curl -L -r 0-8000 <OP_CVRD_RCPNT_PRFL_SPLMTL url>` -> HTTP 206, ok.
- Total size: 404,839,303 bytes (~405 MB). 32 columns.
- (a) NPI column: YES, `Covered_Recipient_NPI`.
- (b) Profile ID: YES, `Covered_Recipient_Profile_ID`, same name as in the general file (value-level match not yet tested). Also `Associated_Covered_Recipient_Profile_ID_1/2`.
- Also: Primary_Specialty, State, Zipcode, OPS taxonomy 1-6, names/address (personal).
- Note for Task 6: NPI exists directly in the general file, so the supplement bridge is optional.

## Task 2: Part B availability
Cmd: download https://data.cms.gov/data.json (18 MB, 3538 datasets), filter titles "Physician & Other Practitioners - by Provider and Service".
- Years available: 2013 to 2024 (12 data years). Earliest 2013, latest 2024. 2016-2024 fully covered.
- API IDs saved in scripts/partb_ids.json:
  2013 ad5e7548-98ab-4325-af4b-b2a7099b9351 | 2014 f63b48ae-946e-48f7-9f56-327a68da4e0b | 2015 f8cdb11a-d5f7-4fbe-aac4-05abc8ee2c83
  2016 7918e22a-fbfb-4a07-9f59-f8aab2b757d4 | 2017 85bf3c9c-2244-490d-ad7d-c34e4c28f8ea | 2018 fb6d9fe8-38c1-4d24-83d4-0b7b291000b2
  2019 867b8ac7-ccb7-4cc9-873d-b24340d89e32 | 2020 c957b49e-1323-49e7-8678-c09da387551d | 2021 31dc2c47-f297-4948-bfb4-075e1bec3a02
  2022 e650987d-01b7-4f09-b75e-b0b075afbf98 | 2023 0e9f2f2b-7bf9-451a-912c-e02e654dd725
  2024 TWO IDs listed in the catalog: 92396110-2aed-4d63-a6a2-5d6207d46a29 (2024a) and 335e5f35-eca6-482d-87b3-f99883e213e3 (2024b).
- Tested 2024a vs 2024b on J9355, J1745, Q5117: identical row counts (10, 1377, 1). Using 2024a. Not proven identical for all codes.
- API filter test (`filter[HCPCS_Cd]=J9355&size=5000`): WORKS. No fallback to yearly CSV needed. API returns all values as strings.
- Sanity counts (rows) J9355 / J1745 / Q5117 by year: 2016 354/1431/0; 2017 319/1437/0; 2018 324/1393/0; 2019 327/1451/0; 2020 90/1424/41; 2021 20/1366/81; 2022 2/1367/61; 2023 8/1352/16; 2024 10/1377/1.
  Pattern is plausible (trastuzumab originator code J9355 fades as biosimilar Q-codes take over). Note rows = NPI x place of service, not doctors.
- Env: pip-installed pandas 3.1.1, pyarrow 26.0.1 into ~/venv. pyspark not on PyPI path used; Spark 4.3.0 imports via PYTHONPATH=$SPARK_HOME/python + py4j zip.

## Task 4: ASP files and qualifying flags
Cmds: `curl -L https://www.cms.gov/medicare/payment/part-b-drugs/asp-pricing-files` (links copied from the page HTML), then `curl` + unzip for 9 files, each in raw/asp_<month-year>/.
Exact links used (https://www.cms.gov/files/zip/...): october-2022-asp-pricing-file.zip; january-2023-, april-2023-, july-2023-, october-2023-, january-2024-, april-2024-, july-2024-, october-2024-asp-pricing-file.zip. All HTTP 200, real zips, NO AMA click-through needed (nothing skipped).
Note: file names inside zips show later revision dates (e.g. "October 2022 ... updated 062223", "Apr 2024 ... updated 030725", "Oct 2024 ... updated 052725"), and some 2024 rows carry "Updated April 2025" notes. These are CMS-revised versions, not the originally published ones.
Parse: scripts/build_asp.py (cp1252, header on line 9, uses the 508 CSV) -> outputs/asp_all.parquet/.csv. Rows per quarter: 2022Q4 663, 2023Q1 734, Q2 749, Q3 787, Q4 798, 2024Q1 821, Q2 819, Q3 846, Q4 864.
Flag logic: substring match on Notes, lower-cased: "8% of reference" / "amp-based" / "lesser of". Scripts: scripts/asp_class_flags.py (outputs/asp_class_flags.txt, asp_class_payment_limits.csv, asp_class_flags.csv), plausibility in outputs/asp_plausibility.txt.

Notes text variants relevant to flags (exact, count over all rows/quarters):
 - "8% of reference add-on applied" (144), also "Updated January 2024 - 8% of reference add-on applied" (13), "Updated April 2025 - 8% of reference add-on applied" (4), "Added January 2023\n8% of reference add-on applied" (1)
 - "AMP-based payment limit" (75), "AMP-based payment limit - Inflation-adjusted coinsurance" (2)
 - "\"lesser of\" methodology applied" (27)
 - Other: "Inflation-adjusted coinsurance" (239), "Added <month year>", "Updated <month year>", seasonal flu / COVID vaccine pointers, MAC-determined, microCurie AWP/WAC text.
 - Notes are free text; the flag is sometimes combined with "Updated/Added" text, so exact-string matching would miss rows. Use substring matching.

Mapping check against ASP short descriptions (latest quarter): all 24 non-missing codes match their class (J1745 "Infliximab not biosimil", Q5103 inflectra, Q5104 renflexis, Q5121 avsola, J9355 trastuzumab excl biosimilar, Q5112 ontruzant, Q5113 herzuma, Q5114 ogivri, Q5116 trazimera, Q5117 kanjinti, J9035 bevacizumab, Q5107 mvasi, Q5118 zirabev, Q5126 alymsys, Q5129 vegzelma, J9312 rituximab, Q5115 truxima, Q5119 ruxience, Q5123 riabni, J1442 filgrastim excl biosimilar, Q5101 zarxio, Q5110 nivestym, Q5125 releuko, J2506 pegfilgrastim ex bio 0.5mg, Q5108 fulphila, Q5111 udenyca, Q5122 nyvepria, Q5127 stimufend, Q5130 fylnetra).
 NOT verifiable in the ASP files: Q5146 (in none of the 9 files, so no price, no description) and Q5120 (present only 2022Q4-2023Q3, description absent in 2024Q4). Q5126 is in 7 quarters, Q5129 in 5, Q5125 in 7, Q5127 5, Q5130 5, (new launches).
 Billing units: infliximab/trastuzumab/bevacizumab/rituximab 10 MG; filgrastim 1 MCG; pegfilgrastim 0.5 MG.

Flag by quarter (8% = "8% of reference add-on applied"; - = Notes has no such flag; blank = code not in that file). Quarters 2022Q4..2024Q4:
 - Always 8% in all 9 quarters: Q5107, Q5118, Q5103, Q5112, Q5113, Q5114, Q5116, Q5117, Q5115, Q5119, Q5123, Q5110.
 - Never flagged: all six originators; pegfilgrastim Q5111, Q5127, Q5130.
 - Changes between quarters (products whose flag status changes):
   Q5126 (bevacizumab): - in 2023Q2, 8% from 2023Q3.  Q5129: - in 2023Q4, 8% from 2024Q1.
   Q5101 (filgrastim, Zarxio): 8% 2022Q4-2024Q2, AMP-based 2024Q3, - in 2024Q4.  Q5125 (Releuko): - 2023Q2, 8% 2023Q3-2024Q2, AMP 2024Q3, - 2024Q4.
   Q5104 (infliximab, Renflexis): - until 2023Q3, 8% from 2023Q4.  Q5121 (Avsola): - 2022Q4, 8% from 2023Q1.
   Q5108 (Fulphila): 8% only in 2023Q1.  Q5120 (Ziextenzo): - 2022Q4, 8% 2023Q1-Q3, absent after.  Q5122 (Nyvepria): 8% only in 2024Q2.
 Interpretation: for 3 classes (trastuzumab, rituximab, bevacizumab) nearly all biosimilars are flagged; infliximab 1 of 3 flagged at Oct 2022; filgrastim 2 of 2 products flagged then lose it in 2024Q3; pegfilgrastim is almost entirely unflagged.
 Caution: a "-" can mean "not flagged" OR "not yet published as flagged"; the revised files carry later edits.

Implausible / unstable limits (outputs/asp_plausibility.txt):
 - Pegfilgrastim originator J2506 limit per 0.5 mg: 131.41 (2022Q4), 135.17, 109.69, 85.71, 74.95, 50.68, 109.75, 55.13, 31.14 (2024Q4); swings +117% (2024Q2), -50%, -44%. Biosimilar pegfilgrastim limits exceed the originator limit by 1.0x to 9.8x (e.g. Q5127 349 vs 31). This series looks unreliable (likely mix of 6 mg dose/on-body kit pricing in a per-0.5 mg code), so treat pegfilgrastim spreads and intensity as low-confidence.
 - Other >40% quarter jumps: Q5101 (+88% 2024Q1, -41%, +46%), Q5113 (+100% 2024Q1), Q5114 (+41%), Q5116 (+52%), Q5117 (-45%), Q5120 (-62%).
 - Biosimilar limit above originator while flagged 8%: infliximab Q5104 up to 1.39x (2022Q4-2023Q3, but these quarters were unflagged), Q5121 1.04x, Q5126 1.03x (both unflagged then). Consistent with 8% eligibility requiring biosimilar ASP <= reference ASP.

5c (done here since it only needs ASP): Design 2 intensity = 0.02 x (originator payment limit / 1.06), Oct 2022 file, per billing unit (outputs/design2_intensity.csv):
 infliximab J1745 limit 35.022 -> 0.6608 per 10 mg (6% add-on = 1.9824)
 trastuzumab J9355 84.401 -> 1.5925 per 10 mg (4.7774)
 bevacizumab J9035 69.722 -> 1.3155 per 10 mg (3.9465)
 rituximab J9312 82.251 -> 1.5519 per 10 mg (4.6557)
 filgrastim J1442 0.987 -> 0.0186 per 1 mcg (0.0559)
 pegfilgrastim J2506 131.414 -> 2.4795 per 0.5 mg (7.4385) [LOW CONFIDENCE, see above]
 Plain language: "intensity" is the extra dollars per billing unit a doctor's office gets because the biosimilar add-on rose from 6% to 8% (of the ORIGINATOR's price); the add-on is paid on top of the drug's average sales price.

## Task 3: Part B rows for class codes (API, no yearly CSV downloads)
Cmd: scripts/pull_partb.py (data.cms.gov API, filter[HCPCS_Cd]=<code>, size=5000, offset paging) for 2013-2024 (2024 = ID 2024a), 31 user codes + 2 extra legacy codes. Kept Rndrng_NPI, Ent_Cd, Prvdr_Type, State, RUCA (added), HCPCS_Cd/Desc (added), Drug_Ind (added), Place_Of_Srvc, Tot_Benes, Tot_Srvcs, Avg_Mdcr_Alowd_Amt. Output: raw/partb_api/partb_class_<year>.parquet. Counts: outputs/partb_pull_counts.csv, outputs/task3_counts.txt.
Rows pulled per year (all 33 codes): 2016 9,748 | 2017 9,476 | 2018 9,188 | 2019 9,039 | 2020 7,929 | 2021 7,370 | 2022 6,942 | 2023 6,194 | 2024 5,634 (2013 8,564; 2014 10,061; 2015 9,803).
Per-code rows (2016..2024), see outputs/task3_counts.txt. Highlights:
 - FINDING: the user's originator codes miss two LEGACY originator codes. J2505 (pegfilgrastim 6 mg) has rows 2016-2021 (2,467 in 2016) and 0 from 2022; J2506 has 0 rows until 2022. J9310 (rituximab 100 mg) has rows 2016-2018 (about 1,650/yr) and 0 after; J9312 starts 2019. Without them, pre-2022 pegfilgrastim and pre-2019 rituximab have NO originator units and the biosimilar share is mechanically 100% or undefined. I pulled J2505 and J9310 as extras (not in the user's list). Unit conversion: J2505 6 mg = 12 x 0.5 mg units; J9310 100 mg = 10 x 10 mg units.
 - Q5113 (Herzuma) and Q5146 return 0 rows in every year (Q5146 is also absent from every ASP file). They carry no information.
 - Q5126, Q5127, Q5129, Q5130, Q5125 first appear in 2023. 2024 counts are lower for many biosimilars (e.g., Q5117 1 row, Q5116 4 rows).
 - HCPCS code descriptions confirm the mapping for pulled codes.
Caveat: rows = NPI x HCPCS x place of service (individuals and organizations); not doctors.

## Task 5a-5b (PySpark local[*], driver 4g, shuffle partitions 16; scripts/feas_5ab.py)
RAM note: 7 GB total, ~5 GB free, so I used 4g not 5g for safety. Runtime 32 s wall for ~100k rows (trivial).
Individual providers only (Ent_Cd='I'). Biosimilar share = biosimilar units / (originator + biosimilar units). Tables in outputs/feas_5ab.txt, outputs/feas_5a_class_year.csv. Two shares: "strict" (user's codes only) and "adjusted" (adds legacy originator codes converted to current billing units).
Biosimilar share of class units, adjusted (2016..2024):
 - bevacizumab: 0.000 0.000 0.000 0.005 0.319 0.576 0.643 0.615 0.720
 - filgrastim: 0.353 0.529 0.727 0.833 0.905 0.935 0.944 0.940 0.942
 - infliximab: 0.000 0.000 0.037 0.059 0.067 0.072 0.090 0.099 0.065
 - pegfilgrastim: 0.000 0.000 0.005 0.126 0.175 0.303 0.441 0.488 0.887   (strict share is 1.000 in 2018-2021 and undefined before: an artifact)
 - rituximab: 0.000 0.000 0.000 0.000 0.084 0.385 0.484 0.471 0.439   (strict: undefined 2016-2018)
 - trastuzumab: 0.000 0.000 0.000 0.000 0.359 0.799 0.975 0.917 0.731
Reading: share was already rising before 2022 in every class (preexisting trend). I do NOT see an obvious break at 2022 in bevacizumab, filgrastim, infliximab, rituximab. Possible breaks: pegfilgrastim 2024 (0.488 -> 0.887, but originator units fall to 41,891, and the J2506 price series is unreliable) and trastuzumab 2024 (down to 0.731 on small counts of 41 doctors). Descriptive only.
Class sizes are not equal: filgrastim, infliximab and bevacizumab have 438-2,009 doctors in 2024; trastuzumab 41.

5b comparison group (outputs/feas_5b_comparison_group.csv). Biosimilars with nonzero individual-provider units before 2022 (2015-2021 years; Oct 2022 cannot be split inside year 2022): 18 products. Zero ever: Q5113, Q5146. First nonzero in 2022: none. First nonzero 2023+: Q5125, Q5126, Q5127, Q5129, Q5130.
 Oct 2022 file: 12 flagged 8%, 6 not flagged. Oct 2023 file: 14 flagged 8%, 3 not flagged, 1 absent (Q5120).
 Unflagged at Oct 2022 = Q5104, Q5121 (infliximab), Q5108, Q5111, Q5120, Q5122 (pegfilgrastim). 4 of the 6 are pegfilgrastim, so "not flagged" is mostly a class label, and 3 pegfilgrastim products stay unflagged through Oct 2023. Within-class contrast exists only for infliximab (Q5103 flagged vs Q5104/Q5121 not, with Q5104 and Q5121 switching to 8% by Oct 2023). Comparison group is small (about 6 products) and confounded with class.
- 21:27:19 download started

## Task 5d: Part B to ASP match (PySpark local[*]; scripts/pull_partb_drugs.py, scripts/feas_5d.py)
Data: ALL individual-provider drug rows (HCPCS_Drug_Ind='Y', Ent_Cd='I') via API for 2023 (398,839 rows, equals the API's own found_rows) and 2024 (390,717), saved to raw/partb_api_alldrugs/. Excluding HCPCS starting 90 or 91 leaves 270,528 rows (2023) and 272,071 (2024). Only 2023 and 2024 were pulled (the ASP files cover Oct 2022-Oct 2024, so these are the fully covered years).
Result: 100.0% of rows, units and allowed spend match an ASP code in the same-year quarters (2023: 865.7M units, $14.6bn; 2024: 1,049.7M units, $17.7bn). Top-20 unmatched list is EMPTY.
Negative control (to make sure 100% is not a bug): matching 2023 against ONLY the Oct 2022 file gives 98.9% of rows / 99.1% of units (61 unmatched codes, top Q5125, J0174, Q4262); against ONLY the Oct 2024 file gives 90.1% rows / 99.5% units (23 unmatched, J1030, J3300, J1040). So the code does detect misses; the union of 4 quarters covers every drug code. Match is on code existence only, not on price availability.
10 largest J-codes by units (2023: J0717, J0897, J1439, J0585, J0878, J2777, J3262, J9271, J1071, J3111; 2024: J1010, J0717, J2777, J0897, J0585, J2403, J1439, J3262, J0174, J3111): unit-weighted Avg_Mdcr_Alowd_Amt / mean ASP payment limit = 0.964 to 0.992 (2023 range 0.964-0.986; 2024 range 0.965-0.992). Ratios near 1 and slightly below: units align with ASP dosage definitions; the allowed amount runs 1-4% under the quarterly limit. Files: outputs/feas_5d.txt, feas_5d_match.csv, feas_5d_jcode_ratio_<yr>.csv.
Plain language: "match rate" = share of Part B drug lines whose billing code has a price in the ASP files; this means the price side of Design 2 can be attached to essentially every drug line.

## Task 6: Part B to Open Payments join test (NPI route available -> RAN)
Download: curl of OP_DTL_GNRL_PGYR2024_P06302026_06032026.csv, 8,970,316,799 bytes (equals Content-Range), 63 s, disk before 73G free, after 65G free. NPI is in the general file, so the supplement bridge was not needed or downloaded.
Convert: scripts/op_to_parquet.py (multiLine CSV, personal names/addresses dropped, 31 of 91 columns kept, contextual text replaced by its length) -> outputs/op_general_2024.parquet (531 MB snappy), 15,498,687 rows, 392 s write (397 s total).
Open Payments 2024 facts (scripts/join_test_b.py; outputs/join_test_b.txt):
 - Rows by recipient type: Physician 9,965,643 rows / 651,919 NPIs; Non-Physician Practitioner 5,495,656 / 336,800; Teaching Hospital 37,388 rows (no NPI, no profile ID).
 - Distinct NPIs 984,069; distinct profile IDs 988,992. NPI null in 51,278 rows (37,388 are teaching hospitals, so 13,890 other rows lack an NPI). All non-null NPIs are 10 digits.
 - Total $3,424,344,413; median payment row $20.40; no negative amounts.
Match (distinct Part B individual NPIs billing my class codes, with at least one 2024 payment record; full data, no sampling):
 2024 Part B: ALL 3,885 of 4,407 = 88.2%. infliximab 1,247/1,464 = 85.2% | trastuzumab 38/41 = 92.7% | bevacizumab 1,778/2,009 = 88.5% | rituximab 626/701 = 89.3% | filgrastim 410/438 = 93.6% | pegfilgrastim 665/735 = 90.5%
 2023 Part B vs OP 2024: ALL 87.3%. 2022 Part B vs OP 2024: ALL 85.5%. (Table: outputs/join_b_match.csv.)
 CAUTION: this is "any payment of any kind from any manufacturer", mostly meals, not payments tied to these drugs. Match rate says the join key works, not that payments are relevant.
 Drug-name check: of 15.5M payment rows, 14.15M name some product, but only 12,907 rows (total $361,070) name any of my class brands or generics (regex on the five drug-name columns, 36 names). That is 0.08% of rows and about 0.01% of dollars. A payment-linking rule based on associated drug name will classify almost everything as "other". The better exposure signal is probably payments from the manufacturers of the class products (manufacturer-name based), needing a brand-to-manufacturer lookup.
 NOT tested: Open Payments for years other than 2024; the profile-ID value-level match to the supplement; Contextual_Information text volume.

## Scaling notes (feeds the cluster justification; wall-clock on this 2-core, 7 GB machine)
 - Open Payments CSV to Parquet: 8.97 GB CSV, 15.5M rows x 91 cols, 392 s write. Only one year; 2016-2024 would be roughly 9 x that (about 1 hour, ~80 GB CSV, disk would be the binding limit with 65G free). pandas would fail: a 9 GB CSV with 91 string columns needs well over 7 GB RAM.
 - Join test: 354 s for one year of OP (several passes over 15.5M rows).
 - Part B API pulls: class codes 12 years about 10 min (100k rows, serial); all drug rows 2 years about 8 min for ~790k rows. The full Part B yearly file is ~9.7M rows (stats endpoint: 9,660,647 rows for 2023); 9 years is ~85M rows, which pandas cannot hold in 7 GB.
 - Class-code analyses (100k rows) are small and run in 30-50 s in Spark; pandas would be fine for those.
 - /usr/bin/time max-RSS figures (about 130-140 MB) only measure the Python launcher; the Spark JVM is a separate process, so they are not Spark memory use.
