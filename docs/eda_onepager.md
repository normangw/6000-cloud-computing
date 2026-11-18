# EDA one-pager: Part B biologics, pharma payments and the ASP add-on

*Associations only. Nothing here is an estimate, a test or a causal claim.*

**Data.** Medicare Part B drug rows for six drug classes, 2013-2024, individual doctors only (97,666 doctor-class-years, 13,292 doctors). Open Payments general payments for **2019-2024** (5.9 to 15.5 million rows per year). **2016-2018 were unavailable** (links not found); 2013-2015 were not requested. ASP payment limits, Oct 2022 to Oct 2024.

**Exposure window.** Exposure is prior-year payments, so it exists only for outcome years **2020-2024**; 2013-2019 are null by design. Launches in 2019 have no clean pre-period (2019 payments serve as baseline exposure measured at launch). Design 1 is cleanest for launches from 2020 onward. The 2019-2022 files are what make the difference-in-differences design usable.

**Biosimilar uptake differs a lot by class (2024 unit share).** Filgrastim 0.94, pegfilgrastim 0.89 (prices low confidence), trastuzumab 0.73 (41 doctors), bevacizumab 0.72, rituximab 0.44, infliximab 0.065. The average doctor can differ from the unit share: bevacizumab 0.135 per doctor vs 0.72 by units, so a few high-volume doctors dominate.

**Payments are widespread but rarely name the drug.** 79.5% to 88.7% of class doctors had at least one payment row in each year (88.2% in 2024). Only 0.08% of 2024 payment rows name a class drug (0.5% in 2019), so payments are linked by paying manufacturer. That link is coarse: Amgen sells originators and biosimilars, and filgrastim has no reliable originator maker (99.4% zero originator-maker payments). The manufacturer table is provisional (no Purple Book).

**Payment groups vs biosimilar share.** Pooled across classes, doctors with high prior-year originator-maker payments had a lower biosimilar share than the bottom group in every year 2020-2024. This mostly reflects class mix. Within classes the direction is mixed (2024: higher in rituximab and pegfilgrastim, lower in infliximab and bevacizumab) and some groups are small. We do not read it as support for or against H3.

**Prices.** Oct 2022 to Oct 2024, biosimilar limits for infliximab, rituximab and bevacizumab sit mostly below the originator by 2024. Pegfilgrastim is excluded from Design 2 treatment.

**Panel for Design 2.** 3,059 doctor-class pairs (2,665 doctors) have at least 2 pre-2022 and 2 post-2022 years; trastuzumab has 14.

**Data quality.** All keys unique; unit totals match raw Part B; Part B-ASP match 100% (2022-2024). Full-file profile (2024): vaccines are 48% of drug rows and organizations 26% (2022-2023 similar), so the filters matter. The 2020 Open Payments file has about half the rows of 2021 (cause not investigated).

**Limits.** Part B excludes hospital-billed claims and suppresses small cells. Single-machine baseline times are logged for Milestone 2. See `outputs/qa_report.md` and `docs/DATA_DICTIONARY.md`.
