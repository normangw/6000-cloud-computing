# QA report: analysis tables

Built from `data/analysis/` (descriptive checks only). 22 PASS, 0 FAIL, 5 INFO (a value to read, not a threshold).

| check | result | pass/fail | meaning |
|---|---|---|---|
| unique key: lookup_class_codes (hcpcs) | 31 rows, 31 distinct keys | PASS | each row is one unit of the key; duplicates would double count |
| unique key: lookup_manufacturers (maker_id+drug_class) | 153 rows, 153 distinct keys | PASS | each row is one unit of the key; duplicates would double count |
| unique key: asp_quarterly (hcpcs+quarter) | 9,627 rows, 9,627 distinct keys | PASS | each row is one unit of the key; duplicates would double count |
| unique key: product_year (hcpcs+year) | 181 rows, 181 distinct keys | PASS | each row is one unit of the key; duplicates would double count |
| unique key: payments_doctor_year (npi+year) | 98,365 rows, 98,365 distinct keys | PASS | each row is one unit of the key; duplicates would double count |
| unique key: payments_doctor_class_year (npi+drug_class+year) | 590,190 rows, 590,190 distinct keys | PASS | each row is one unit of the key; duplicates would double count |
| unique key: doctor_class_year (npi+drug_class+year) | 97,666 rows, 97,666 distinct keys | PASS | each row is one unit of the key; duplicates would double count |
| unique key: class_year (drug_class+year) | 71 rows, 71 distinct keys | PASS | each row is one unit of the key; duplicates would double count |
| unique key: sample_1pct (npi+drug_class+year) | 1,096 rows, 151 doctors | PASS | sample keeps whole doctors, so panels stay intact |
| Part B years in doctor_class_year | 2013-2024 (12 years) | PASS | all 12 Part B years 2013-2024 are present |
| Open Payments years loaded | 2015, 2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024 | INFO | not loaded: [2013, 2014]. 2013 was not requested and 2014 was skipped because the 2014 file has no NPI column; see docs/eda_log.md |
| ASP quarters | 2021Q1 to 2024Q4 (13 quarters) | INFO | ASP files exist only from 2021Q1; quarters not downloaded between them: ['2022Q1', '2022Q2', '2022Q3'] |
| no negative units, spend or payments | 20 columns checked, 0 negative values | PASS | all counts and dollar columns are zero or positive |
| shares within 0-1 | 8 columns, 0 outside | PASS | share columns are valid proportions |
| sensitivity column >= main column: payments_doctor_class_year | 590,190 rows with values, 0 violations | PASS | partners can only add dollars to the biosimilar side, never remove them |
| sensitivity column >= main column: payments_doctor_year | 98,365 rows with values, 0 violations | PASS | partners can only add dollars to the biosimilar side, never remove them |
| sensitivity column >= main column: doctor_class_year | 69,321 rows with values, 0 violations | PASS | partners can only add dollars to the biosimilar side, never remove them |
| partner rows flagged and separate | 10 partner rows of 153; roles among main rows: {'biosimilar': 127, 'originator': 16} | PASS | main exposure roles come only from Purple Book strict and same-family rows; partners feed only the sensitivity column |
| Part B to ASP match on HCPCS (2021-2024) | 2021: 100% codes, 100.0% units (same-year codes 100%); 2022: 100% codes, 100.0% units (same-year codes 100%); 2023: 100% codes, 100.0% units (same-year codes 100%); 2024: 100% codes, 100.0% units (same-year codes 100%) | PASS | every billed class code has an ASP price in some quarter of the ASP files; Part B years before 2021 have no ASP file (not applicable) |
| asp_quarterly: original quarters unchanged | 7,081 original rows vs 7,081 rows of the same quarters in the new table; identical = True | PASS | adding 2021 must not change any existing 2022Q4-2024Q4 value |
| asp_quarterly: added quarters | ['2021Q1', '2021Q2', '2021Q3', '2021Q4']: {'2021Q1': 632, '2021Q2': 635, '2021Q3': 639, '2021Q4': 640} rows; same 11 columns = True; 8%-flag rows 0; AMP-based 22 | PASS | same schema as the original; no '8% of reference' flag is expected before the October 2022 rule change |
| asp_quarterly: spread rule | spread null exactly where AMP-based or limit missing: True; non-null spread = limit x 6/106: True | PASS | spread per unit follows the same formula in every quarter |
| Part B NPI to Open Payments (share of class doctors with any payment row that year) | 2015: 89.1%; 2016: 88.2%; 2017: 87.6%; 2018: 87.1%; 2019: 86.6%; 2020: 79.5%; 2021: 85.7%; 2022: 87.7%; 2023: 88.7%; 2024: 88.2% | INFO | years without an Open Payments file ([2013, 2014]) are not applicable. Earlier feasibility check found 88.2% for 2024; compare |
| doctor_class_year unit totals vs raw Part B class totals (individual, non-vaccine, x multiplier) | 71 class-years, max /diff/ = 0.000000% | PASS | tolerance 0.1%; raw totals come straight from raw/partb_api, so nothing was lost or double counted in the build |
| doctors with >=2 pre-2022 and >=2 post-2022 years (2022 excluded; years with class units > 0) | 2,665 doctors overall; bevacizumab 1,342/5,766; filgrastim 244/2,462; infliximab 788/3,840; pegfilgrastim 335/5,078; rituximab 336/4,218; trastuzumab 14/1,009 | INFO | doctors who could contribute to an event-study style panel; trastuzumab is thin because of small-cell suppression |
| prior-year payment columns: null exactly when the prior Open Payments year is missing | available outcome years: 2016-2024; null (not zero) for [2013, 2014, 2015] | PASS | payment columns are null for outcome years [2013, 2014, 2015] because the previous year's Open Payments file is not loaded; nulls are not zeros. payments_prior_year_available flags it |
| zero-fill inside covered years | 8,609 doctor-class-years have 0 (no payment row in the prior year) | INFO | within covered years a doctor with no payment row is coded 0, which is a real zero |

## Row counts and distinct keys

| table | key | rows | distinct_keys |
|---|---|---|---|
| lookup_class_codes | hcpcs | 31 | 31 |
| lookup_manufacturers | maker_id+drug_class | 153 | 153 |
| asp_quarterly | hcpcs+quarter | 9627 | 9627 |
| product_year | hcpcs+year | 181 | 181 |
| payments_doctor_year | npi+year | 98365 | 98365 |
| payments_doctor_class_year | npi+drug_class+year | 590190 | 590190 |
| doctor_class_year | npi+drug_class+year | 97666 | 97666 |
| class_year | drug_class+year | 71 | 71 |

## Part B to ASP match by year

| year | hcpcs_with_units | in_asp | code_match | unit_weighted_match | code_match_same_year |
|---|---|---|---|---|---|
| 2013 | 5 |  |  |  |  |
| 2014 | 6 |  |  |  |  |
| 2015 | 7 |  |  |  |  |
| 2016 | 7 |  |  |  |  |
| 2017 | 7 |  |  |  |  |
| 2018 | 10 |  |  |  |  |
| 2019 | 13 |  |  |  |  |
| 2020 | 21 |  |  |  |  |
| 2021 | 24 | 24.0 | 1.0 | 1.0 | 1.0 |
| 2022 | 24 | 24.0 | 1.0 | 1.0 | 1.0 |
| 2023 | 29 | 29.0 | 1.0 | 1.0 | 1.0 |
| 2024 | 28 | 28.0 | 1.0 | 1.0 | 1.0 |

## Part B NPI to Open Payments by year

| year | class_npis | with_any_payment_row | match_rate |
|---|---|---|---|
| 2013 | 6100 |  |  |
| 2014 | 6590 |  |  |
| 2015 | 6386 | 5690.0 | 0.891 |
| 2016 | 6321 | 5577.0 | 0.8823 |
| 2017 | 6288 | 5507.0 | 0.8758 |
| 2018 | 6143 | 5348.0 | 0.8706 |
| 2019 | 6113 | 5295.0 | 0.8662 |
| 2020 | 5715 | 4541.0 | 0.7946 |
| 2021 | 5325 | 4563.0 | 0.8569 |
| 2022 | 5124 | 4493.0 | 0.8769 |
| 2023 | 4738 | 4204.0 | 0.8873 |
| 2024 | 4407 | 3885.0 | 0.8816 |

## Prior-year payment coverage by outcome year

| year | rows | prior_available | prior_total_null | prior_op_year_loaded |
|---|---|---|---|---|
| 2013 | 8536 | 0.0 | 1.0 | False |
| 2014 | 10039 | 0.0 | 1.0 | False |
| 2015 | 9770 | 0.0 | 1.0 | False |
| 2016 | 9591 | 1.0 | 0.0 | True |
| 2017 | 9402 | 1.0 | 0.0 | True |
| 2018 | 9086 | 1.0 | 0.0 | True |
| 2019 | 8795 | 1.0 | 0.0 | True |
| 2020 | 7601 | 1.0 | 0.0 | True |
| 2021 | 7031 | 1.0 | 0.0 | True |
| 2022 | 6590 | 1.0 | 0.0 | True |
| 2023 | 5837 | 1.0 | 0.0 | True |
| 2024 | 5388 | 1.0 | 0.0 | True |

## Unit reconciliation (largest absolute differences)

| year | drug_class | raw_units | units_total | class_year_units | pct_diff |
|---|---|---|---|---|---|
| 2013 | bevacizumab | 4221015.1 | 4221015.1 | 4221015.1 | 0.0 |
| 2013 | infliximab | 8984021.0 | 8984021.0 | 8984021.0 | 0.0 |
| 2013 | pegfilgrastim | 2107320.0 | 2107320.0 | 2107320.0 | 0.0 |
| 2013 | rituximab | 7961895.0 | 7961895.0 | 7961895.0 | 0.0 |
| 2013 | trastuzumab | 476786.0 | 476786.0 | 476786.0 | 0.0 |
| 2014 | bevacizumab | 4076626.2 | 4076626.2 | 4076626.2 | 0.0 |
| 2014 | filgrastim | 60995114.0 | 60995114.0 | 60995114.0 | 0.0 |
| 2014 | infliximab | 8705977.9 | 8705977.9 | 8705977.9 | 0.0 |

## Columns with any nulls (full list: outputs/tables/qa_null_share.csv)

| table | column | null_share |
|---|---|---|
| lookup_manufacturers | pb_applicant | 0.0654 |
| lookup_manufacturers | pb_brands | 0.0654 |
| lookup_manufacturers | pb_bla_numbers | 0.0654 |
| lookup_manufacturers | pb_brand_in_class_config | 0.0654 |
| lookup_manufacturers | pb_licensure | 0.0654 |
| asp_quarterly | payment_limit | 0.0017 |
| asp_quarterly | notes_raw | 0.88 |
| asp_quarterly | spread_per_unit | 0.0119 |
| asp_quarterly | drug_class | 0.9654 |
| asp_quarterly | product_type | 0.9654 |
| product_year | mean_payment_limit_per_unit | 0.5525 |
| product_year | share_of_quarters_flag_8pct | 0.5525 |
| product_year | share_of_quarters_amp_based | 0.5525 |
| product_year | design2_treated | 0.5304 |
| product_year | design2_intensity | 0.2044 |
| doctor_class_year | payments_prior_year_from_originator_maker | 0.2902 |
| doctor_class_year | payments_prior_year_from_biosimilar_makers | 0.2902 |
| doctor_class_year | payments_prior_year_from_biosimilar_makers_incl_partners | 0.2902 |
| doctor_class_year | payments_prior_year_from_both_role_makers | 0.2902 |
| doctor_class_year | payments_prior_year_other | 0.2902 |
| doctor_class_year | payments_prior_year_total | 0.2902 |
| class_year | spend_biosimilar | 0.4366 |
| class_year | biosimilar_spend_share | 0.4366 |
