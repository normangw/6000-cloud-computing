# EDA one-pager: Part B biologics, pharma payments and the ASP add-on

*Associations only. Nothing here is an estimate, a test or a causal claim.*

**Data.** Medicare Part B drug rows for six drug classes, 2013-2024, individual doctors only (97,666 doctor-class-years, 13,292 doctors). Open Payments general payments for **2019-2024** (5.9 to 15.5 million rows per year). **2016-2018 were unavailable** (links not found); 2013-2015 were not requested. ASP payment limits, Oct 2022 to Oct 2024.

**Exposure window.** Exposure is prior-year payments, so it exists only for outcome years **2020-2024**; 2013-2019 are null by design. Launches in 2019 have no clean pre-period (2019 payments serve as baseline exposure measured at launch). Design 1 is cleanest for launches from 2020 onward.

**How payers are linked to drug classes.** We use the FDA Purple Book (October 2026 file). Its "applicant" is the **license holder**, which is not always the company that pays doctors. Rule: a payer counts for a class side (originator or biosimilar) if its name equals a license holder or it is in the **same corporate family** (Pfizer, Janssen, Genentech USA, Celltrion, Accord Healthcare, Lupin entities). Commercial partners (Organon, Merck, Teva, Coherus, Mylan) are flagged and appear only in sensitivity columns (`*_incl_partners`), never in the main exposure. **Exposure is manufacturer-level and coarse**: companies such as Pfizer, Janssen and Amgen also pay doctors for unrelated products.

**Amgen.** Originator maker in filgrastim (Neupogen) and pegfilgrastim (Neulasta); biosimilar maker in bevacizumab, infliximab, rituximab and trastuzumab; never both within one class. Identifying Amgen as the filgrastim originator moved doctor-years with prior-year originator-maker payments in filgrastim from 0.6% to 49.1%. In rituximab it fell from 48.8% to 42.2% once unrelated entities (Celgene, Roche AG, Chugai) were dropped.

**Biosimilar uptake differs by class (2024 unit share).** Filgrastim 0.94, pegfilgrastim 0.89 (prices low confidence), trastuzumab 0.73 (41 doctors), bevacizumab 0.72, rituximab 0.44, infliximab 0.065. The average doctor can differ: bevacizumab 0.135 per doctor vs 0.72 by units, so a few high-volume doctors dominate.

**Payments are widespread but rarely name the drug.** 79.5% to 88.7% of class doctors had a payment row each year (88.2% in 2024). Only 0.08% of 2024 payment rows name a class drug. Between 48% and 68% of covered doctor-class-years have $0 from the originator's side (47.8% infliximab to 67.8% trastuzumab; filgrastim 50.9%).

**Payment groups vs biosimilar share.** Within each class, comparing doctors in the top and bottom quartile of nonzero prior-year originator-side payments (zero-payment doctors shown separately; 48% to 68% of doctor-years are zero), unit-weighted biosimilar share in 2024 is lower for the top group in bevacizumab (0.69 vs 0.80), infliximab (0.03 vs 0.05) and pegfilgrastim (0.93 vs 0.97), about equal in rituximab (0.41 vs 0.39) and higher in filgrastim (0.99 vs 0.91). In 2020 the top group was clearly higher only in bevacizumab (filgrastim equal). There is no consistent direction across classes or years, trastuzumab has 7 doctors per group in 2024, and we do not read this as support for or against H3.

**Prices and panel.** Biosimilar limits for infliximab, rituximab and bevacizumab sit mostly below the originator by 2024; pegfilgrastim is excluded from Design 2. 3,059 doctor-class pairs (2,665 doctors) have at least 2 pre-2022 and 2 post-2022 years; trastuzumab has 14.

**Data quality.** All keys unique; unit totals match raw Part B; Part B-ASP match 100% (2022-2024); sensitivity columns never fall below the main ones. Vaccines are 48% of drug rows and organizations 26% in the 2024 full file, so the filters matter. The 2020 Open Payments file has about half the rows of 2021 because of a COVID-shaped dip (all 12 months present; January-February normal, April at 22% of the 2019/2021 average, partial recovery), not truncation; it lowers the 2020 payment match rate to 79.5%. The class doctor count falls from 6,100 (2013) to 4,407 (2024), but 2013 has no filgrastim rows (6,590 in 2014, so -33% to 2024), and exits cluster at the 11-beneficiary suppression threshold (78-80% of recent leavers had all rows under 20 beneficiaries vs 36-38% of stayers); the fall mixes suppression with lower volume per doctor and cannot be read as exit.

**Limits.** Part B excludes hospital-billed claims and suppresses small cells. See `outputs/qa_report_20261118_pb.md` and `docs/DATA_DICTIONARY.md`.
