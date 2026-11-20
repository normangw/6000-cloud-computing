"""Append the 2026-11-20 additions to docs/DATA_DICTIONARY.md (in place, once): source notes (Open Payments 2015-2024, 2015 renaming, out-of-range
dates, ASP 2021), the *_20261120_pb tables and the launch_year_by_code table. Types come from data/analysis/schemas/<table>.json; text for
unchanged columns is reused from the existing sections. Usage: python -I scripts/16_dictionary_addendum2.py <project_root>"""
import csv
import json
import re
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
md = root / "docs/DATA_DICTIONARY.md"
S = root / "data/analysis/schemas"
text = md.read_text()
if "Addendum 2026-11-20" in text:
    sys.exit("addendum 2 already present")
old, cur = {}, None
for line in text.splitlines():
    m = re.match(r"## (\w+)", line)
    if m:
        cur = m.group(1); old[cur] = {}
    elif cur and line.startswith("| ") and not line.startswith("| column") and not line.startswith("|---"):
        c = [x.strip() for x in line.strip("|").split("|")]
        if len(c) >= 5:
            old[cur][c[0]] = (c[2], c[3], " | ".join(c[4:]))

OP = "Open Payments general payments"
TABLES = {  # new table -> (source section to reuse, description, column overrides)
 "asp_quarterly_20261120_pb": ("asp_quarterly", "asp_quarterly plus the four 2021 quarters (key: hcpcs + quarter). Same 11 columns and the same rules as `asp_quarterly`; the original 2022Q4-2024Q4 rows are identical (verified). Quarters present: 2021Q1-Q4 and 2022Q4-2024Q4 (2022Q1-Q3 were not downloaded). 2021 is the pre-IRA baseline: no row carries the 8% flag. `product_year` and the Design 2 treatment flag were NOT rebuilt from this table (the flag stays limited to 2022Q4 and later).", {}),
 "lookup_manufacturers_20261120_pb": ("lookup_manufacturers_20261118_pb", "Paying manufacturer x class side with the Purple Book rule (strict exact name + same corporate family; partners flagged), recomputed against the manufacturers of Open Payments 2015-2024 (key: maker_id + drug_class). Every row of the 2026-11-18 version is kept with the same role, applicant, rule and partner flag (verified); new rows are manufacturers that appear only in 2015-2018.", {
   "op_rows_2015_2024": (OP, "sum of rows for this company, 2015-2024", "How many payment rows the company has in the loaded years (renamed from op_rows_2019_2024; the years now cover 2015-2024)"),
   "op_usd_2015_2024": (OP, "sum of amounts, 2015-2024", "Dollar value of those rows (renamed from op_usd_2019_2024)")}),
 "payments_doctor_year_20261120_pb": ("payments_doctor_year_20261118_pb", "Doctor x year payments for Open Payments years 2015-2024 (key: npi + year), Purple Book family rule. Rows and values for 2019-2024 are identical to `payments_doctor_year_20261118_pb` (verified); 2015-2018 rows are new. Years 2013 (not requested) and 2014 (file has no NPI) are absent.", {}),
 "payments_doctor_class_year_20261120_pb": ("payments_doctor_class_year_20261118_pb", "Same as `payments_doctor_year_20261120_pb` with the maker's role judged within each class (key: npi + drug_class + year). Every payment is repeated for each class: do not sum across classes.", {}),
 "doctor_class_year_20261120_pb": ("doctor_class_year_20261118_pb", "Main analysis table with prior-year exposure for outcome years 2016-2024 (key: npi + drug_class + year; partitioned by year). 2015 payments feed outcome 2016. Outcome years 2013-2015 stay null (not zero) because the previous year's file is not loaded; payments_prior_year_available flags it. Units and Part B columns, and all values for outcome years 2020-2024, are identical to `doctor_class_year_20261118_pb` (verified).", {}),
}
out = ["\n---\n", "# Addendum 2026-11-20: Open Payments 2015-2024, ASP 2021, launch-year table\n",
       "## Source notes\n",
       "- **Open Payments years now loaded: 2015-2024** (ten program years, Parquet in `data/interim/op_<year>/` with the same 31 columns for every year). 2013 was not requested and **2014 was skipped** because its file has no recipient NPI column (only the profile ID, which could be linked to an NPI only through the 405 MB Covered Recipient Profile Supplement; that file was not downloaded). Prior-year exposure therefore exists for outcome years **2016-2024**.",
       "- **Files and refresh dates** (from the file names): 2018 and 2017 refreshed 2025-01-30; 2016 2024-01-18; 2015 2023-01-20; 2019-2024 as in `docs/eda_log.md`. Only the General Payments detail file (`OP_DTL_GNRL`) was taken from each zip.",
       "- **2015 column renaming** (2019+ name <- name in the 2015 file): `Covered_Recipient_NPI` <- `Physician_NPI`; `Covered_Recipient_Profile_ID` <- `Physician_Profile_ID`; `Covered_Recipient_Specialty_1` <- `Physician_Specialty`; drug names `Name_of_Drug_or_Biological_or_Device_or_Medical_Supply_1..5` <- `Name_of_Associated_Covered_Drug_or_Biological1..5`; NDC `Associated_Drug_or_Biological_NDC_1..5` <- `NDC_of_Associated_Covered_Drug_or_Biological1..5`. The per-product indicator columns do not exist in 2015, so `indicator_1..5` are all null. All other fields have identical names. Check: 100% of non-null 2015 NPIs have 10 digits and 89.1% of Part B class doctors match.",
       "- **392 payment rows in 2015 have a payment date outside 2015** (2014: 343, 2016: 29, plus a few impossible years such as 2101 and 3015). They are source data-entry errors and were left as they are; every row keeps its program year 2015.",
       "- **ASP 2021:** `asp_quarterly_20261120_pb` adds 2021Q1-Q4 (files `January/April/July/October 2021 ASP Pricing File`, direct CMS links). The 2019 and 2020 ASP files require accepting the AMA license and have not been added.\n"]
for t, (src, desc, over) in TABLES.items():
    sch = {f["name"]: f["type"] for f in json.loads((S / f"{t}.json").read_text())["fields"]}
    ref = old.get(src, {})
    out += [f"\n## {t}\n", desc + "\n", "| column | type | source | formula | plain-language meaning |", "|---|---|---|---|---|"]
    for c, ty in sch.items():
        if c in over:
            s_, f_, m_ = over[c]
        elif c in ref:
            s_, f_, m_ = ref[c]
        else:
            sys.exit(f"{t}.{c}: no documentation (source section {src})")
        out.append(f"| {c} | {ty} | {s_} | {f_} | {m_} |".replace("\n", " "))
# launch_year_by_code (CSV)
lp = root / "outputs/tables/launch_year_by_code_20261120.csv"
cols = next(csv.reader(open(lp)))
LD = {"class": ("lookup_class_codes", "-", "Drug class"), "hcpcs": ("lookup_class_codes", "-", "Biosimilar Q-code (23 codes in the six classes)"),
      "brand": ("lookup_class_codes", "-", "Brand name of the biosimilar"),
      "first_year_any_doctors": ("product_year", "min year with doctors > 0", "First Part B year anyone billed the code"),
      "first_year_11plus_doctors": ("product_year", "min year with doctors >= 11", "First year at least 11 doctors billed the code (empty if never; Ontruzant Q5112)"),
      "doctors_that_year": ("product_year", "doctors in first_year_11plus_doctors", "Number of doctors that year"),
      "BLA Number": ("Purple Book (Oct 2026 file)", "-", "FDA license number"), "Applicant": ("Purple Book (Oct 2026 file)", "-", "License holder"),
      "pb_licensure_date": ("Purple Book (Oct 2026 file)", "earliest 'Approval Date' of the Original submission", "Date of initial licensure (the 'Date of First Licensure' column is empty for biosimilars)"),
      "pb_licensure_year": ("derived", "year of pb_licensure_date", "Licensure year"),
      "gap_years_partb_minus_licensure": ("derived", "first_year_11plus_doctors - pb_licensure_year", "Years between licensure and the first year with at least 11 doctors (licensure is not US launch)")}
out += ["\n## launch_year_by_code (outputs/tables/launch_year_by_code_20261120.csv)\n",
        "One row per biosimilar Q-code in the six classes. Summary per class: `launch_year_class_summary_20261120.csv` (first biosimilar year, Part B years before it, and how many of them have prior-year Open Payments exposure).\n",
        "| column | source | formula | plain-language meaning |", "|---|---|---|---|"]
for c in cols:
    if c not in LD:
        sys.exit(f"launch table column without documentation: {c}")
    out.append(f"| {c} | {LD[c][0]} | {LD[c][1]} | {LD[c][2]} |")
md.write_text(text.rstrip("\n") + "\n" + "\n".join(out) + "\n")
print("appended", len(TABLES), "tables plus source notes and the launch table")
