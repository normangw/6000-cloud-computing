# Data dictionary: data/analysis/ tables

Types come from the schema JSON files in `data/analysis/schemas/`. All doctor IDs (NPI) are join keys only; names and street addresses are not in any table. 'Part B' means Medicare Part B by Provider and Service; 'ASP' means average sales price. These are descriptive tables: nothing here is an estimate or a test.

`sample_1pct` (CSV and Parquet) has the same columns as `doctor_class_year`, for a random 1% of doctors (seed 42, 151 doctors).


## lookup_class_codes

One row per HCPCS billing code in the six drug classes (key: hcpcs). Source of truth is configs/classes.yaml.

| column | type | source | formula | plain-language meaning |
|---|---|---|---|---|
| hcpcs | string | configs/classes.yaml | - | Medicare billing code for one drug product (J = originator, Q = biosimilar) |
| drug_class | string | configs/classes.yaml | - | Drug family: infliximab, trastuzumab, bevacizumab, rituximab, filgrastim, pegfilgrastim |
| product_type | string | configs/classes.yaml | - | 'originator' (the first, brand-name biologic) or 'biosimilar' (a later, FDA-approved near-copy) |
| brand_name | string | configs/classes.yaml | - | Brand name, used only to find payments that name the product |
| unit_multiplier | double | configs/classes.yaml | J2505 = 12, J9310 = 10, else 1 | Converts a legacy code's billing unit into the current code's unit (J2505 6 mg = 12 x 0.5 mg; J9310 100 mg = 10 x 10 mg) |
| is_legacy | boolean | configs/classes.yaml | - | True for the older code that was replaced (J2505, J9310) |
| billing_unit | string | configs/classes.yaml | - | What one billing unit means for the current code (e.g. 10 mg) |
| low_confidence_prices | boolean | configs/classes.yaml | pegfilgrastim = true | True when ASP prices look unreliable; such classes are kept in descriptive tables and Design 1 but excluded from Design 2 |

## lookup_manufacturers

Paying manufacturer x class role (key: maker_id + drug_class). PROVISIONAL: built from Open Payments rows that name a class brand; the Purple Book file was not obtained.

| column | type | source | formula | plain-language meaning |
|---|---|---|---|---|
| maker_id | string | Open Payments general payments | Applicable_Manufacturer_..._Making_Payment_ID | Company ID in Open Payments (a company, not a person) |
| maker_name | string | Open Payments general payments | most frequent name for the ID | Company name |
| drug_class | string | lookup_class_codes | brand named in the payment row | Class whose brand the payment row named |
| role | string | derived | originator_maker if only originator brands named; biosimilar_maker if only biosimilar; both if both | Which side of the class the maker sells, as seen in payment rows |
| evidence_rows | long | Open Payments general payments | sum of rows naming the class brand, years 2019-2024 | How many payment rows support the role; makers under 5 rows are dropped |
| evidence_usd | double | Open Payments general payments | sum of Total_Amount_of_Payment_USDollars on those rows | Dollar value of the supporting rows |
| evidence_brands | string | lookup_class_codes | - | Brand names found |
| years_seen | string | Open Payments general payments | - | Years in which supporting rows appear |
| source | string | derived | constant | How the table was built; replace if a Purple Book file is supplied |

## asp_quarterly

One row per HCPCS code per quarter, 2022Q4-2024Q4 (key: hcpcs + quarter).

| column | type | source | formula | plain-language meaning |
|---|---|---|---|---|
| hcpcs | string | ASP payment limit files | - | Billing code |
| quarter | string | ASP payment limit files | - | Quarter of the payment limit file (e.g. 2023Q2) |
| payment_limit | double | ASP payment limit files | - | Medicare payment limit per billing unit, USD (ASP plus the add-on) |
| dosage | string | ASP payment limit files | - | Billing-unit text from the file |
| notes_raw | string | ASP payment limit files | - | Original notes text (where the flags come from) |
| flag_8pct | boolean | ASP payment limit files | notes contain '8% of reference add-on applied' | True when a qualifying biosimilar is paid ASP + 8% of the reference ASP instead of 6% |
| flag_amp_based | boolean | ASP payment limit files | notes contain 'AMP-based payment limit' | True when the limit is based on average manufacturer price, not ASP; excluded from price analysis |
| flag_lesser_of | boolean | ASP payment limit files | notes contain 'lesser of' | True when the 'lesser of' payment methodology applies |
| spread_per_unit | double | derived | payment_limit x 6/106; null where flag_amp_based | Dollar add-on per unit: the 6% on top of the ASP, which is what a doctor earns above the drug's cost (assumes ASP+6%) |
| drug_class | string | lookup_class_codes | join on hcpcs | Class of the code (null for non-class codes) |
| product_type | string | lookup_class_codes | join on hcpcs | originator or biosimilar |

## product_year

One row per class product (HCPCS) per Part B year, 2013-2024 (key: hcpcs + year). Individual providers only, vaccines excluded.

| column | type | source | formula | plain-language meaning |
|---|---|---|---|---|
| hcpcs | string | Part B by Provider and Service (class-code pull) | - | Billing code |
| drug_class | string | lookup_class_codes | - | Class |
| product_type | string | lookup_class_codes | - | originator or biosimilar |
| year | long | Part B by Provider and Service (class-code pull) | - | Part B data year |
| doctors | long | Part B by Provider and Service (class-code pull) | distinct Rndrng_NPI | Doctors who billed the code that year (small cells are suppressed in the source) |
| units_original | double | Part B by Provider and Service (class-code pull) | sum Tot_Srvcs | Billing units in the code's own unit |
| units | double | Part B by Provider and Service (class-code pull) | sum Tot_Srvcs x unit_multiplier | Billing units converted so legacy and current codes add up |
| spend_estimate | double | Part B by Provider and Service (class-code pull) | sum Tot_Srvcs x Avg_Mdcr_Alowd_Amt | Estimated Medicare allowed dollars (an estimate: average amount times services) |
| mean_payment_limit_per_unit | double | ASP payment limit files | mean payment_limit over the year's quarters, AMP-based rows excluded | Average ASP price per unit (null before 2022 and where all quarters are AMP-based) |
| share_of_quarters_flag_8pct | double | ASP payment limit files | mean of flag_8pct over the year's quarters | Share of the year's quarters paid at ASP+8% (0-1) |
| share_of_quarters_amp_based | double | ASP payment limit files | mean of flag_amp_based over the year's quarters | Share of the year's quarters with an AMP-based limit (0-1) |
| first_year_nonzero_units | long | Part B by Provider and Service (class-code pull) | min year with units > 0 | First year the code was billed |
| preexisting_before_oct2022 | boolean | derived | biosimilar and first_year_nonzero_units <= 2021 | True if the biosimilar had units before the Oct 2022 rule change |
| design2_treated | boolean | derived | biosimilar, not pegfilgrastim, flag_8pct in >= 75% of the nine ASP quarters | Design 2 (exploratory) treatment flag; null for originators and pegfilgrastim |
| design2_intensity | double | derived | 0.02 x (originator payment limit 2022Q4 / 1.06) per unit; null for pegfilgrastim | Dollar value of the extra 2 points per unit. It is a class-level number, filled on every row of the class (originators too); use it on biosimilar rows |
| low_confidence | boolean | derived | drug_class == pegfilgrastim | Prices unreliable; excluded from Design 2 |
| price_basis | string | derived | asp_limit if mean_payment_limit_per_unit is present and not low confidence, else partb_allowed | Which price ranked the product |
| ranking_price_per_unit | double | derived | mean_payment_limit_per_unit, else spend_estimate / units | Price per converted unit used to pick the highest-priced product in a class-year |

## payments_doctor_year

Doctor x year payments from Open Payments for doctors who bill a class code (key: npi + year). Only doctors with at least one payment row appear.

| column | type | source | formula | plain-language meaning |
|---|---|---|---|---|
| npi | string | Open Payments general payments | Covered_Recipient_NPI | Doctor ID, kept only as a join key (names and addresses are dropped) |
| year | integer | Open Payments general payments | Program_Year | Payment year |
| total_payments | double | Open Payments general payments | sum amount | All general payments to the doctor that year, USD |
| n_payments | double | Open Payments general payments | sum Number_of_Payments_Included | Count of payments |
| payments_from_originator_maker | double | Open Payments general payments | sum amount where the maker's role is originator_maker in any class | USD from makers that sell an originator |
| payments_from_biosimilar_makers | double | Open Payments general payments | same with biosimilar_maker | USD from makers that sell only biosimilars (in the classes seen) |
| payments_from_both_role_makers | double | Open Payments general payments | same with role 'both' (or different roles across classes, e.g. Amgen) | USD from makers on both sides; the coarse spot in the link |
| payments_other | double | Open Payments general payments | maker not in lookup_manufacturers | USD from all other manufacturers |
| top_nature_of_payment | string | Open Payments general payments | Nature_of_Payment with the largest USD | Main kind of payment (e.g. food and beverage) |

## payments_doctor_class_year

Same as payments_doctor_year but with the maker's role judged within each class (key: npi + drug_class + year). Every payment is repeated for each of the six classes, so do not sum across classes.

| column | type | source | formula | plain-language meaning |
|---|---|---|---|---|
| npi | string | Open Payments general payments | - | Doctor ID (join key) |
| year | integer | Open Payments general payments | - | Payment year |
| drug_class | string | lookup_class_codes | cross join | Class used to judge the maker's role |
| total_payments | double | Open Payments general payments | sum amount | All payments to the doctor that year (same in every class) |
| payments_from_originator_maker | double | Open Payments general payments | role in this class = originator_maker | USD from the class originator's maker |
| payments_from_biosimilar_makers | double | Open Payments general payments | role in this class = biosimilar_maker | USD from makers of this class's biosimilars |
| payments_from_both_role_makers | double | Open Payments general payments | role in this class = both | USD from makers on both sides in this class |
| payments_other | double | Open Payments general payments | no role in this class | USD from makers with no role in this class |

## doctor_class_year

Doctor x class x year, the main analysis table (key: npi + drug_class + year; partitioned by year). Individual providers, vaccines excluded.

| column | type | source | formula | plain-language meaning |
|---|---|---|---|---|
| npi | string | Part B by Provider and Service (class-code pull) | Rndrng_NPI | Doctor ID (join key only) |
| drug_class | string | lookup_class_codes | - | Class |
| year | long | Part B by Provider and Service (class-code pull) | - | Part B year (the outcome year) |
| specialty | string | Part B by Provider and Service (class-code pull) | Rndrng_Prvdr_Type | Doctor's specialty |
| state | string | Part B by Provider and Service (class-code pull) | Rndrng_Prvdr_State_Abrvtn | State |
| ruca | string | Part B by Provider and Service (class-code pull) | Rndrng_Prvdr_RUCA | Rural-urban code of the practice area |
| entity_type | string | Part B by Provider and Service (class-code pull) | Rndrng_Prvdr_Ent_Cd | 'I' = individual |
| units_originator | double | Part B by Provider and Service (class-code pull) | sum units for originator codes | Converted units of the originator |
| units_biosimilar | double | Part B by Provider and Service (class-code pull) | sum units for biosimilar codes | Converted units of biosimilars |
| units_total | double | Part B by Provider and Service (class-code pull) | sum units | All converted units in the class |
| spend_estimate | double | Part B by Provider and Service (class-code pull) | sum Tot_Srvcs x Avg_Mdcr_Alowd_Amt | Estimated allowed dollars |
| n_benes_total | long | Part B by Provider and Service (class-code pull) | sum Tot_Benes | Beneficiaries (summed over codes, so a person on two codes counts twice) |
| biosimilar_share | double | derived | units_biosimilar / units_total; null if units_total = 0 | Design 1 outcome: share of the doctor's class units that are biosimilar (0-1) |
| highest_priced_product_share | double | derived | units of the class-year's highest ranking_price_per_unit product / units_total | Share of units on the most expensive product (0-1) |
| n_pre2022_years | long | derived | years <= 2021 with units_total > 0, per npi x class | Years of data before 2022 |
| n_post2022_years | long | derived | years >= 2023 with units_total > 0, per npi x class | Years of data after 2022 |
| post_2022 | integer | derived | 1 if year >= 2023 | After-period flag for Design 2 |
| transition_2022 | boolean | derived | year == 2022 | 2022 is a transition year, in neither period |
| payment_year | long | derived | year - 1 | Year of the Open Payments file used as exposure |
| payments_prior_year_from_originator_maker | double | payments_doctor_class_year | joined on payment_year; 0 if no row | Prior-year USD from the class originator's maker. NULL when the prior-year file is not loaded |
| payments_prior_year_from_biosimilar_makers | double | payments_doctor_class_year | same | Prior-year USD from biosimilar makers of the class (null if no file) |
| payments_prior_year_from_both_role_makers | double | payments_doctor_class_year | same | Prior-year USD from makers on both sides (null if no file) |
| payments_prior_year_other | double | payments_doctor_class_year | same | Prior-year USD from other makers (null if no file) |
| payments_prior_year_total | double | payments_doctor_class_year | same | Prior-year total USD (null if no file; 0 means a loaded year with no payment row) |
| payments_prior_year_available | boolean | derived | payment_year is a loaded Open Payments year (2019-2024) | True for outcome years 2020-2024; false means the payment columns are null by design, not zero |

## class_year

One row per class per year (key: drug_class + year), summed from doctor_class_year and product_year.

| column | type | source | formula | plain-language meaning |
|---|---|---|---|---|
| drug_class | string | lookup_class_codes | - | Class |
| year | integer | Part B by Provider and Service (class-code pull) | - | Part B year |
| doctors | long | doctor_class_year | distinct npi | Doctors billing the class |
| units_originator | double | doctor_class_year | sum | Converted originator units |
| units_biosimilar | double | doctor_class_year | sum | Converted biosimilar units |
| units_total | double | doctor_class_year | sum | All converted units |
| spend_estimate | double | doctor_class_year | sum | Estimated allowed dollars |
| mean_doctor_biosimilar_share | double | doctor_class_year | mean of biosimilar_share across doctors | Average doctor's biosimilar share (each doctor counts once) |
| spend_originator | double | product_year | sum spend_estimate, originator | Estimated dollars on the originator |
| spend_biosimilar | double | product_year | sum spend_estimate, biosimilars | Estimated dollars on biosimilars |
| n_biosimilar_products_active | long | product_year | count biosimilar codes with units > 0 | Biosimilar products on the market and billed |
| biosimilar_share | double | derived | units_biosimilar / units_total | Biosimilar share of class units (unit-weighted, 0-1) |
| originator_share | double | derived | units_originator / units_total | Originator share (0-1) |
| biosimilar_spend_share | double | derived | spend_biosimilar / spend_estimate | Biosimilar share of estimated dollars (0-1) |

---

# Addendum 2026-11-18: Purple Book family-rule tables (`*_20261118_pb`)

Matching rule (owner decision): a payer counts for a class side if its name equals a Purple Book applicant (license holder) or it belongs to the same corporate family (Pfizer entities, Janssen entities, Genentech USA, Celltrion entities, Accord Healthcare, Lupin Inc.). Purple Book applicants are license holders, not necessarily the paying company. Exposure is manufacturer-level and coarse: a manufacturer such as Pfizer, Janssen or Amgen pays doctors for many unrelated products. Commercial partners (Organon, Merck, Teva, Coherus, Mylan) appear only in `partner_added` rows and the `*_incl_partners` sensitivity columns. Fresenius USA entities and Samsung Medison were not applied. The original tables (`lookup_manufacturers`, `payments_doctor_year`, `payments_doctor_class_year`, `doctor_class_year`, `sample_1pct`) are kept unchanged; `sample_1pct` still carries the old payment columns.


## lookup_manufacturers_20261118_pb

Paying manufacturer x class side, REBUILT from the Purple Book (key: maker_id + drug_class). Main rows = exact name match to a license holder (applicant) or same corporate family as one; partner rows (partner_added = true) are flagged and never used for the main exposure columns. Supersedes `lookup_manufacturers` (provisional, kept) for exposure; `lookup_manufacturers_purplebook_20261118` (strict only, 28 rows) is also kept.

| column | type | source | formula | plain-language meaning |
|---|---|---|---|---|
| maker_id | string | Open Payments general payments | - | Company ID in Open Payments (a company, not a person) |
| drug_class | string | lookup_class_codes | - | Class |
| maker_name | string | Open Payments general payments | most frequent name for the ID | Company name |
| role | string | Purple Book (raw/purplebook, October 2026 file) | originator = 351(a) license of the class reference brand; biosimilar = 351(k) license referencing it; partners are labelled biosimilar | Side of the class this company is on. Labels are 'originator'/'biosimilar' (the provisional table used 'originator_maker'/'biosimilar_maker') |
| pb_applicant | string | Purple Book (raw/purplebook, October 2026 file) | Applicant column (the BLA license holder), several joined with '; ' | License holder the match is based on (null for partner rows). The payer may be a different company in the same family |
| pb_brands | string | Purple Book (raw/purplebook, October 2026 file) | Proprietary Name | Brands of that license holder in the class |
| pb_bla_numbers | string | Purple Book (raw/purplebook, October 2026 file) | BLA Number | License numbers |
| pb_brand_in_class_config | bool | configs/classes.yaml | brand found in classes.yaml | False means a Purple Book biosimilar with no Part B billing code in our six classes |
| pb_licensure | string | Purple Book (raw/purplebook, October 2026 file) | Licensure | Licensed, or Voluntarily Revoked (IDEC, Rituxan) |
| match_rule | string | derived | exact_normalized_name | same_corporate_family:<family> | commercial_partner | How the company was tied to the class side |
| partner_added | bool | derived | true for Organon, Merck, Teva, Coherus, Mylan rows | Commercial partners added from general knowledge; they feed only the *_incl_partners sensitivity columns |
| op_rows_2019_2024 | int64 | Open Payments general payments | sum of rows for this company, 2019-2024 | How many payment rows the company has in the loaded years |
| op_usd_2019_2024 | double | Open Payments general payments | sum of amounts | Dollar value of those rows |
| source | string | derived | purple_book for main rows; open_payments_names_partner_flag for partner rows | Where the row comes from |
| pb_file | string | derived | - | Purple Book file used |

## payments_doctor_year_20261118_pb

Doctor x year payments with the Purple Book family rule (key: npi + year). Same as `payments_doctor_year` plus the sensitivity column. Roles are judged across all classes, so Amgen (originator in filgrastim and pegfilgrastim, biosimilar maker in four classes) lands in `payments_from_both_role_makers`.

| column | type | source | formula | plain-language meaning |
|---|---|---|---|---|
| npi | string | Open Payments general payments | Covered_Recipient_NPI | Doctor ID, kept only as a join key (names and addresses are dropped) |
| year | integer | Open Payments general payments | Program_Year | Payment year |
| total_payments | double | Open Payments general payments | sum amount | All general payments to the doctor that year, USD |
| n_payments | double | Open Payments general payments | sum Number_of_Payments_Included | Count of payments |
| payments_from_originator_maker | double | Open Payments general payments | sum amount where the maker's role is originator_maker in any class | USD from originator-side companies: the license holder and its same-corporate-family entities (Purple Book rule) |
| payments_from_biosimilar_makers | double | Open Payments general payments | same with biosimilar_maker | USD from biosimilar-side companies: license holders and same-family entities, partners excluded |
| payments_from_biosimilar_makers_incl_partners | double | derived | payments_from_biosimilar_makers + payments from partner-flagged companies (partner_added = true) that have no main role | SENSITIVITY column: biosimilar-side dollars if commercial partners (Organon, Merck, Teva, Coherus, Mylan) are counted. Always >= the main column |
| payments_from_both_role_makers | double | Open Payments general payments | same with role 'both' (or different roles across classes, e.g. Amgen) | USD from makers on both sides; the coarse spot in the link |
| payments_other | double | Open Payments general payments | maker not in lookup_manufacturers | USD from all other manufacturers |
| top_nature_of_payment | string | Open Payments general payments | Nature_of_Payment with the largest USD | Main kind of payment (e.g. food and beverage) |

## payments_doctor_class_year_20261118_pb

Doctor x class x year payments with the family rule and roles judged within each class (key: npi + drug_class + year). Every payment is repeated for each class: do not sum across classes.

| column | type | source | formula | plain-language meaning |
|---|---|---|---|---|
| npi | string | Open Payments general payments | - | Doctor ID (join key) |
| year | integer | Open Payments general payments | - | Payment year |
| drug_class | string | lookup_class_codes | cross join | Class used to judge the maker's role |
| total_payments | double | Open Payments general payments | sum amount | All payments to the doctor that year (same in every class) |
| payments_from_originator_maker | double | Open Payments general payments | role in this class = originator_maker | USD from originator-side companies: the license holder and its same-corporate-family entities (Purple Book rule) |
| payments_from_biosimilar_makers | double | Open Payments general payments | role in this class = biosimilar_maker | USD from biosimilar-side companies: license holders and same-family entities, partners excluded |
| payments_from_biosimilar_makers_incl_partners | double | derived | main biosimilar dollars + partner-flagged dollars for that class | SENSITIVITY column; always >= payments_from_biosimilar_makers |
| payments_from_both_role_makers | double | Open Payments general payments | role in this class = both | USD from makers on both sides in this class |
| payments_other | double | Open Payments general payments | no role in this class | USD from makers with no role in this class |

## doctor_class_year_20261118_pb

Main analysis table rebuilt with the family rule (key: npi + drug_class + year; partitioned by year). Units and Part B columns are identical to `doctor_class_year`; only the payment columns change. Prior-year coverage is unchanged (2020-2024).

| column | type | source | formula | plain-language meaning |
|---|---|---|---|---|
| npi | string | Part B by Provider and Service (class-code pull) | Rndrng_NPI | Doctor ID (join key only) |
| drug_class | string | lookup_class_codes | - | Class |
| year | long | Part B by Provider and Service (class-code pull) | - | Part B year (the outcome year) |
| specialty | string | Part B by Provider and Service (class-code pull) | Rndrng_Prvdr_Type | Doctor's specialty |
| state | string | Part B by Provider and Service (class-code pull) | Rndrng_Prvdr_State_Abrvtn | State |
| ruca | string | Part B by Provider and Service (class-code pull) | Rndrng_Prvdr_RUCA | Rural-urban code of the practice area |
| entity_type | string | Part B by Provider and Service (class-code pull) | Rndrng_Prvdr_Ent_Cd | 'I' = individual |
| units_originator | double | Part B by Provider and Service (class-code pull) | sum units for originator codes | Converted units of the originator |
| units_biosimilar | double | Part B by Provider and Service (class-code pull) | sum units for biosimilar codes | Converted units of biosimilars |
| units_total | double | Part B by Provider and Service (class-code pull) | sum units | All converted units in the class |
| spend_estimate | double | Part B by Provider and Service (class-code pull) | sum Tot_Srvcs x Avg_Mdcr_Alowd_Amt | Estimated allowed dollars |
| n_benes_total | long | Part B by Provider and Service (class-code pull) | sum Tot_Benes | Beneficiaries (summed over codes, so a person on two codes counts twice) |
| biosimilar_share | double | derived | units_biosimilar / units_total; null if units_total = 0 | Design 1 outcome: share of the doctor's class units that are biosimilar (0-1) |
| highest_priced_product_share | double | derived | units of the class-year's highest ranking_price_per_unit product / units_total | Share of units on the most expensive product (0-1) |
| n_pre2022_years | long | derived | years <= 2021 with units_total > 0, per npi x class | Years of data before 2022 |
| n_post2022_years | long | derived | years >= 2023 with units_total > 0, per npi x class | Years of data after 2022 |
| post_2022 | integer | derived | 1 if year >= 2023 | After-period flag for Design 2 |
| transition_2022 | boolean | derived | year == 2022 | 2022 is a transition year, in neither period |
| payment_year | long | derived | year - 1 | Year of the Open Payments file used as exposure |
| payments_prior_year_from_originator_maker | double | payments_doctor_class_year | joined on payment_year; 0 if no row | Prior-year USD from the class originator's license holder and its same-family entities (null when the prior-year file is not loaded) |
| payments_prior_year_from_biosimilar_makers | double | payments_doctor_class_year | same | Prior-year USD from biosimilar-side license holders and same-family entities, partners excluded (null if no file) |
| payments_prior_year_from_biosimilar_makers_incl_partners | double | payments_doctor_class_year_20261118_pb | joined on payment_year; null when payments_prior_year_available is false | SENSITIVITY column next to the main one: prior-year dollars from biosimilar-side companies plus commercial partners. Never used in the main exposure |
| payments_prior_year_from_both_role_makers | double | payments_doctor_class_year | same | Prior-year USD from makers on both sides (null if no file) |
| payments_prior_year_other | double | payments_doctor_class_year | same | Prior-year USD from other makers (null if no file) |
| payments_prior_year_total | double | payments_doctor_class_year | same | Prior-year total USD (null if no file; 0 means a loaded year with no payment row) |
| payments_prior_year_available | boolean | derived | payment_year is a loaded Open Payments year (2019-2024) | True for outcome years 2020-2024; false means the payment columns are null by design, not zero |
