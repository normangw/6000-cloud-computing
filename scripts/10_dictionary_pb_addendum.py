"""Append the *_20261118_pb tables to docs/DATA_DICTIONARY.md (in place, once). Types come from data/analysis/schemas/<table>.json;
text for unchanged columns is reused from the existing dictionary; new or changed columns are documented here.
Usage: python scripts/10_dictionary_pb_addendum.py <project_root>"""
import json
import re
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
md = root / "docs/DATA_DICTIONARY.md"
S = root / "data/analysis/schemas"
text = md.read_text()
if "20261118_pb" in text:
    sys.exit("addendum already present")

# existing rows: table -> column -> (source, formula, meaning)
old = {}
cur = None
for line in text.splitlines():
    m = re.match(r"## (\w+)", line)
    if m:
        cur = m.group(1); old[cur] = {}
    elif cur and line.startswith("| ") and not line.startswith("| column") and not line.startswith("|---"):
        c = [x.strip() for x in line.strip("|").split("|")]
        if len(c) >= 5:
            old[cur][c[0]] = (c[2], c[3], " | ".join(c[4:]))

PB = "Purple Book (raw/purplebook, October 2026 file)"
OP = "Open Payments general payments"
NEW = {
 "lookup_manufacturers_20261118_pb": ("Paying manufacturer x class side, REBUILT from the Purple Book (key: maker_id + drug_class). Main rows = exact name match to a license holder (applicant) or same corporate family as one; partner rows (partner_added = true) are flagged and never used for the main exposure columns. Supersedes `lookup_manufacturers` (provisional, kept) for exposure; `lookup_manufacturers_purplebook_20261118` (strict only, 28 rows) is also kept.", {
  "maker_id": (OP, "-", "Company ID in Open Payments (a company, not a person)"),
  "maker_name": (OP, "most frequent name for the ID", "Company name"),
  "drug_class": ("lookup_class_codes", "-", "Class"),
  "role": (PB, "originator = 351(a) license of the class reference brand; biosimilar = 351(k) license referencing it; partners are labelled biosimilar", "Side of the class this company is on. Labels are 'originator'/'biosimilar' (the provisional table used 'originator_maker'/'biosimilar_maker')"),
  "pb_applicant": (PB, "Applicant column (the BLA license holder), several joined with '; '", "License holder the match is based on (null for partner rows). The payer may be a different company in the same family"),
  "pb_brands": (PB, "Proprietary Name", "Brands of that license holder in the class"),
  "pb_bla_numbers": (PB, "BLA Number", "License numbers"),
  "pb_brand_in_class_config": ("configs/classes.yaml", "brand found in classes.yaml", "False means a Purple Book biosimilar with no Part B billing code in our six classes"),
  "pb_licensure": (PB, "Licensure", "Licensed, or Voluntarily Revoked (IDEC, Rituxan)"),
  "match_rule": ("derived", "exact_normalized_name | same_corporate_family:<family> | commercial_partner", "How the company was tied to the class side"),
  "partner_added": ("derived", "true for Organon, Merck, Teva, Coherus, Mylan rows", "Commercial partners added from general knowledge; they feed only the *_incl_partners sensitivity columns"),
  "op_rows_2019_2024": (OP, "sum of rows for this company, 2019-2024", "How many payment rows the company has in the loaded years"),
  "op_usd_2019_2024": (OP, "sum of amounts", "Dollar value of those rows"),
  "source": ("derived", "purple_book for main rows; open_payments_names_partner_flag for partner rows", "Where the row comes from"),
  "pb_file": ("derived", "-", "Purple Book file used")}),
 "payments_doctor_year_20261118_pb": ("Doctor x year payments with the Purple Book family rule (key: npi + year). Same as `payments_doctor_year` plus the sensitivity column. Roles are judged across all classes, so Amgen (originator in filgrastim and pegfilgrastim, biosimilar maker in four classes) lands in `payments_from_both_role_makers`.", {
  "payments_from_biosimilar_makers_incl_partners": ("derived", "payments_from_biosimilar_makers + payments from partner-flagged companies (partner_added = true) that have no main role", "SENSITIVITY column: biosimilar-side dollars if commercial partners (Organon, Merck, Teva, Coherus, Mylan) are counted. Always >= the main column")}),
 "payments_doctor_class_year_20261118_pb": ("Doctor x class x year payments with the family rule and roles judged within each class (key: npi + drug_class + year). Every payment is repeated for each class: do not sum across classes.", {
  "payments_from_biosimilar_makers_incl_partners": ("derived", "main biosimilar dollars + partner-flagged dollars for that class", "SENSITIVITY column; always >= payments_from_biosimilar_makers")}),
 "doctor_class_year_20261118_pb": ("Main analysis table rebuilt with the family rule (key: npi + drug_class + year; partitioned by year). Units and Part B columns are identical to `doctor_class_year`; only the payment columns change. Prior-year coverage is unchanged (2020-2024).", {
  "payments_prior_year_from_biosimilar_makers_incl_partners": ("payments_doctor_class_year_20261118_pb", "joined on payment_year; null when payments_prior_year_available is false", "SENSITIVITY column next to the main one: prior-year dollars from biosimilar-side companies plus commercial partners. Never used in the main exposure")}),
}
OVERRIDE_NOTE = {   # main payment columns whose meaning changed with the rule
    "payments_from_originator_maker": "USD from originator-side companies: the license holder and its same-corporate-family entities (Purple Book rule)",
    "payments_from_biosimilar_makers": "USD from biosimilar-side companies: license holders and same-family entities, partners excluded",
    "payments_prior_year_from_originator_maker": "Prior-year USD from the class originator's license holder and its same-family entities (null when the prior-year file is not loaded)",
    "payments_prior_year_from_biosimilar_makers": "Prior-year USD from biosimilar-side license holders and same-family entities, partners excluded (null if no file)",
}
BASE = {"payments_doctor_year_20261118_pb": "payments_doctor_year", "payments_doctor_class_year_20261118_pb": "payments_doctor_class_year",
        "doctor_class_year_20261118_pb": "doctor_class_year"}
out = ["\n---\n", "# Addendum 2026-11-18: Purple Book family-rule tables (`*_20261118_pb`)\n",
       "Matching rule (owner decision): a payer counts for a class side if its name equals a Purple Book applicant (license holder) or it belongs to the same corporate family "
       "(Pfizer entities, Janssen entities, Genentech USA, Celltrion entities, Accord Healthcare, Lupin Inc.). Purple Book applicants are license holders, not necessarily the paying "
       "company. Exposure is manufacturer-level and coarse: a manufacturer such as Pfizer, Janssen or Amgen pays doctors for many unrelated products. "
       "Commercial partners (Organon, Merck, Teva, Coherus, Mylan) appear only in `partner_added` rows and the `*_incl_partners` sensitivity columns. "
       "Fresenius USA entities and Samsung Medison were not applied. The original tables (`lookup_manufacturers`, `payments_doctor_year`, "
       "`payments_doctor_class_year`, `doctor_class_year`, `sample_1pct`) are kept unchanged; `sample_1pct` still carries the old payment columns.\n"]
for t, (desc, cols) in NEW.items():
    sch = {f["name"]: f["type"] for f in json.loads((S / f"{t}.json").read_text())["fields"]}
    out += [f"\n## {t}\n", desc + "\n", "| column | type | source | formula | plain-language meaning |", "|---|---|---|---|---|"]
    ref = old.get(BASE.get(t, ""), {})
    for c, ty in sch.items():
        if c in cols:
            s_, f_, m_ = cols[c]
        elif c in OVERRIDE_NOTE and c in ref:
            s_, f_, _ = ref[c]; m_ = OVERRIDE_NOTE[c]
        elif c in ref:
            s_, f_, m_ = ref[c]
        else:
            sys.exit(f"{t}.{c}: no documentation")
        out.append(f"| {c} | {ty} | {s_} | {f_} | {m_} |".replace("\n", " "))
md.write_text(text.rstrip("\n") + "\n" + "\n".join(out) + "\n")
print("appended", len(NEW), "tables")
