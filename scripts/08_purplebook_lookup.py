"""Purple Book -> class/applicant mapping, comparison with the provisional Open Payments lookup, and a rebuilt lookup_manufacturers.
Self-contained (pandas + pyarrow) so it can run with `python -I` from another directory (the Purple Book CSV is untrusted data).
Usage: python -I scripts/08_purplebook_lookup.py <project_root> <purplebook_csv> <YYYYMMDD>
Writes NEW dated files only (never overwrites): outputs/tables/pb_*_<date>.csv and data/analysis/lookup_manufacturers_purplebook_<date>/.
Descriptive only. Applicant = BLA license holder; Open Payments records the paying company, which can differ."""
import glob
import io
import json
import re
import sys
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

root, pb_csv, date = Path(sys.argv[1]).resolve(), Path(sys.argv[2]), sys.argv[3]
T, A = root / "outputs/tables", root / "data/analysis"
outs = {k: T / f"pb_{k}_{date}.csv" for k in ("class_products", "applicant_roles", "comparison", "family_candidates")}
lk_dir = A / f"lookup_manufacturers_purplebook_{date}"
for p in [*outs.values(), lk_dir]:
    if p.exists():
        sys.exit(f"{p} exists; refusing to overwrite")

# ---- parse: the file has a title block, a 12-row changes table, then the full table starting at the 2nd header
lines = pb_csv.read_text(encoding="utf-8-sig", errors="replace").replace("\r", "").split("\n")
hdr = [i for i, l in enumerate(lines) if l.startswith("N/R/U,Applicant")]
assert len(hdr) == 2, hdr
d = pd.read_csv(io.StringIO("\n".join(lines[hdr[1]:])), dtype=str, keep_default_na=False)
d.columns = [c.strip() for c in d.columns]
for c in d.columns:
    d[c] = d[c].str.strip()
print("full table:", d.shape, "| 351(a):", int((d["License Type"] == "351(a)").sum()),
      "| 351(k):", int(d["License Type"].str.startswith("351(k)").sum()))

STEMS = ["pegfilgrastim", "filgrastim", "infliximab", "trastuzumab", "bevacizumab", "rituximab"]   # pegfilgrastim first
REF = {"infliximab": {"Remicade"}, "trastuzumab": {"Herceptin"}, "bevacizumab": {"Avastin"}, "rituximab": {"Rituxan"},
       "filgrastim": {"Neupogen"}, "pegfilgrastim": {"Neulasta", "Neulasta Onpro"}}
d["drug_class"] = d["Proper Name"].str.extract(r"(?i)^(pegfilgrastim|filgrastim|infliximab|trastuzumab|bevacizumab|rituximab)", expand=False).str.lower()
c = d[d.drug_class.notna()].copy()
cfg = pd.read_parquet(A / "lookup_class_codes")
cfg_brands = set(cfg.brand_name.str.lower())


def role(r):
    refs = REF[r.drug_class]
    if r["License Type"] == "351(a)" and r["Proprietary Name"] in refs:
        return "originator"
    if r["License Type"].startswith("351(k)") and r["Ref. Product Proprietary Name"] in refs:
        return "biosimilar"
    return "other_product"      # e.g. Zymfentra (351(a) SC infliximab-dyyb), Lytenava, hyaluronidase combinations


c["pb_role"] = c.apply(role, axis=1)
c["brand_in_class_config"] = c["Proprietary Name"].str.lower().isin(cfg_brands)
keep = ["drug_class", "pb_role", "Applicant", "BLA Number", "Proprietary Name", "Proper Name", "License Type", "Marketing Status",
        "Licensure", "Ref. Product Proprietary Name", "brand_in_class_config"]
prod = c[keep].drop_duplicates().sort_values(["drug_class", "pb_role", "Proprietary Name"])
prod.to_csv(outs["class_products"], index=False)
print("class product records:", len(prod), prod.groupby(["drug_class", "pb_role"]).size().unstack(fill_value=0).to_dict("index"))

# ---- applicant roles per class
ar = (prod[prod.pb_role != "other_product"].groupby(["drug_class", "Applicant"])
      .agg(roles=("pb_role", lambda s: "+".join(sorted(set(s)))), brands=("Proprietary Name", lambda s: "; ".join(sorted(set(s)))),
           bla=("BLA Number", lambda s: "; ".join(sorted(set(s)))), in_config=("brand_in_class_config", "max"),
           status=("Licensure", lambda s: "; ".join(sorted(set(s))))).reset_index())
ar["role"] = ar.roles.map(lambda r: "both" if "+" in r else r)
ar.to_csv(outs["applicant_roles"], index=False)

# ---- Open Payments makers (all loaded years)
mk = pd.concat([pd.read_csv(f, dtype={"maker_id": str}).assign(year=int(Path(f).name.split("_")[1]))
                for f in glob.glob(str(T / "op_20*_manufacturers_all.csv"))])
mk = mk.groupby("maker_id").agg(maker_name=("maker_name", lambda s: s.value_counts().index[0]), rows=("rows", "sum"), usd=("usd", "sum")).reset_index()

DROP = {"inc", "llc", "ltd", "limited", "co", "corp", "corporation", "company", "sa", "ag", "lp", "the", "a", "an"}


def norm(n):
    n = re.sub(r"(?i),?\s*a pfizer company", "", str(n)).lower().replace("&", " and ")
    return " ".join(t for t in re.sub(r"[^a-z0-9 ]", " ", n).split() if t not in DROP)


def fam(n):
    t = norm(n).split()
    return " ".join(t[:2]) if t and t[0] in {"dr", "bio"} else (t[0] if t else "")


mk["norm"], mk["fam"] = mk.maker_name.map(norm), mk.maker_name.map(fam)
ar["norm"], ar["fam"] = ar.Applicant.map(norm), ar.Applicant.map(fam)

# ---- rule A (strict): exact normalized entity name
rowsA = []
for r in ar.itertuples():
    for m in mk[mk.norm == r.norm].itertuples():
        rowsA.append({"maker_id": m.maker_id, "maker_name": m.maker_name, "drug_class": r.drug_class, "role": r.role, "pb_applicant": r.Applicant,
                      "pb_brands": r.brands, "pb_bla_numbers": r.bla, "pb_brand_in_class_config": bool(r.in_config), "pb_licensure": r.status,
                      "match_rule": "exact_normalized_name", "op_rows_2019_2024": int(m.rows), "op_usd_2019_2024": float(m.usd),
                      "source": "purple_book", "pb_file": pb_csv.name})
lk = pd.DataFrame(rowsA)
assert not lk.duplicated(["maker_id", "drug_class"]).any(), "maker_id maps to two roles in one class"
print("rebuilt lookup rows:", len(lk), "| applicants with no exact Open Payments entity:",
      sorted(set(ar.Applicant) - set(lk.pb_applicant)))

# ---- rule B: same company family (first word) but a different entity: candidates for owner approval
fb = []
for r in ar.itertuples():
    for m in mk[(mk.fam == r.fam) & (mk.norm != r.norm)].itertuples():
        fb.append({"drug_class": r.drug_class, "pb_role": r.role, "pb_applicant": r.Applicant, "maker_id": m.maker_id, "maker_name": m.maker_name,
                   "op_rows_2019_2024": int(m.rows), "op_usd_2019_2024": float(m.usd), "match_rule": "same_first_word_family (UNAPPROVED)"})
fb = pd.DataFrame(fb).sort_values("op_usd_2019_2024", ascending=False)
fb.to_csv(outs["family_candidates"], index=False)

# ---- compare with the provisional lookup (by company family)
prov = pd.read_parquet(A / "lookup_manufacturers")
prov["fam"] = prov.maker_name.map(fam)
prov["role"] = prov.role.replace({"originator_maker": "originator", "biosimilar_maker": "biosimilar"})   # same labels as the Purple Book side
rows = []
for cls in STEMS:
    p, b = prov[prov.drug_class == cls], ar[ar.drug_class == cls]
    for f in sorted(set(p.fam) | set(b.fam)):
        pr, br = p[p.fam == f], b[b.fam == f]
        pv = "/".join(sorted(set(pr.role))) or "-"
        bv = "/".join(sorted(set(br.role))) or "-"
        kind = "agree" if pv == bv else ("provisional_only" if bv == "-" else ("purple_book_only" if pv == "-" else "DIFFERENT"))
        rows.append({"drug_class": cls, "company_family": f, "provisional_role": pv, "purple_book_role": bv, "result": kind,
                     "provisional_names": "; ".join(sorted(set(pr.maker_name))), "pb_applicants": "; ".join(sorted(set(br.Applicant))),
                     "provisional_evidence_rows": int(pr.evidence_rows.sum()) if len(pr) else 0})
cmp_ = pd.DataFrame(rows)
cmp_.to_csv(outs["comparison"], index=False)

# ---- write the rebuilt lookup (Parquet folder, one file) + schema JSON
lk_dir.mkdir(parents=True)
tbl = pa.Table.from_pandas(lk, preserve_index=False)
pq.write_table(tbl, lk_dir / "part-00000.parquet", compression="snappy")
(A / "schemas" / f"lookup_manufacturers_purplebook_{date}.json").write_text(json.dumps(
    {"type": "struct", "fields": [{"name": f.name, "type": str(f.type)} for f in tbl.schema]}, indent=2))
lk.drop(columns=["pb_file"]).to_csv(T / f"lookup_manufacturers_purplebook_{date}.csv", index=False)

pd.set_option("display.width", 260); pd.set_option("display.max_colwidth", 46); pd.set_option("display.max_rows", 300)
print("\n=== applicants per class (Purple Book)"); print(ar[["drug_class", "role", "Applicant", "brands", "in_config", "status"]].to_string(index=False))
print("\n=== rebuilt lookup (strict exact-name matches)"); print(lk[["drug_class", "role", "maker_name", "pb_applicant", "op_rows_2019_2024"]].sort_values(["drug_class", "role"]).to_string(index=False))
print("\n=== comparison with provisional lookup (by company family)"); print(cmp_[["drug_class", "company_family", "provisional_role", "purple_book_role", "result", "provisional_names"]].to_string(index=False))
print("\n=== result counts"); print(cmp_.result.value_counts().to_string())
print("\n=== top family candidates for approval"); print(fb.head(14)[["drug_class", "pb_role", "pb_applicant", "maker_name", "op_rows_2019_2024"]].to_string(index=False))
