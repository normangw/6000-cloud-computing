"""Builds the analysis extract for the frozen specifications (docs/spec_freeze_20261126.md) and checks the samples against the freeze.

Reads (existing tables only): data/analysis/doctor_class_year_20261120_pb, payments_doctor_class_year_20261120_pb, payments_doctor_year_20261120_pb,
lookup_manufacturers_20261120_pb (via outputs/tables), outputs/tables/op_<year>_manufacturers_all.csv, data/interim/op_class_2019.parquet (placebo B).
Writes: (1) <outdir>/doctor_year.csv and <outdir>/doctors.csv with ANONYMOUS integer doctor ids (no NPI) for the estimation script; they are doctor-level,
live outside the repository and are never committed; (2) outputs/tables/results_sample_check_20261127.csv (aggregates only).
Stops with a non-zero exit if the at-risk / event counts differ from the freeze (bevacizumab 387 / 220, rituximab 982 / 492)."""
import sys, os, glob
import numpy as np, pandas as pd, pyarrow.dataset as ds
from pathlib import Path

out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
A = Path("data/analysis"); T = Path("outputs/tables")
res_path = T / "results_sample_check_20261127.csv"
if res_path.exists(): sys.exit(f"{res_path} exists; refusing to overwrite")
L = 2020
ONC = {"Hematology-Oncology", "Medical Oncology"}; NONPHYS = {"Nurse Practitioner", "Physician Assistant", "Certified Clinical Nurse Specialist"}
rd = lambda p, cols: ds.dataset(p, format="parquet", partitioning="hive").to_table(columns=cols).to_pandas()
d = rd(A / "doctor_class_year_20261120_pb", ["npi", "drug_class", "year", "specialty", "state", "units_originator", "units_biosimilar", "units_total", "biosimilar_share", "entity_type"])
d["year"] = d.year.astype(int); d = d[d.drug_class.isin(["bevacizumab", "rituximab"])].copy()
spec = d.groupby(["npi", "drug_class"]).specialty.agg(lambda s: s.mode().iloc[0]).rename("spec")
st = d.groupby(["npi", "drug_class"]).state.agg(lambda s: s.mode().iloc[0] if s.notna().any() else "NA").rename("state_mode")
d = d.join(spec, on=["npi", "drug_class"]).join(st, on=["npi", "drug_class"])
d = d[~d.spec.isin(NONPHYS)]                      # physicians only (optometry kept)
pc = rd(A / "payments_doctor_class_year_20261120_pb", ["npi", "year", "drug_class", "payments_from_originator_maker", "payments_from_biosimilar_makers", "payments_other"]); pc["year"] = pc.year.astype(int)
py = rd(A / "payments_doctor_year_20261120_pb", ["npi", "year", "payments_other"]).rename(columns={"payments_other": "placeboA"}); py["year"] = py.year.astype(int)

# placebo B: top 15 payers by total dollars over 2015-2019 that are not a maker (any role, partners included) in any of the six classes
lk = pd.read_csv(T / "lookup_manufacturers_20261120_pb.csv", dtype={"maker_id": str})
class_makers = set(lk.maker_id)
tot = pd.concat([pd.read_csv(T / f"op_{y}_manufacturers_all.csv", dtype={"maker_id": str}) for y in range(2015, 2020)]).groupby("maker_id").usd.sum().sort_values(ascending=False)
topB = [m for m in tot.index if m not in class_makers][:15]
o19 = pd.concat([pd.read_parquet(f, columns=["npi", "maker_id", "amount", "program_year"]) for f in glob.glob("data/interim/op_class_2019.parquet/*.parquet")])
o19["maker_id"] = o19.maker_id.astype(str); o19 = o19[o19.program_year.astype(str) == "2019"]
placeboB = o19[o19.maker_id.isin(topB)].groupby("npi").amount.sum().rename("placeboB_2019")

rows = []; docs = []; check = []
for c in ("bevacizumab", "rituximab"):
    x = d[d.drug_class == c]
    risk = set(x[(x.year == L - 1) & (x.units_originator > 0)].npi)
    g = {"bevacizumab": ONC, "rituximab": ONC | {"Rheumatology"}}[c]
    for strat, specs in (("oncology (hem-onc + medical oncology)", ONC), ("rheumatology", {"Rheumatology"})):
        if strat == "rheumatology" and c != "rituximab": continue
        ids = set(x[x.spec.isin(specs)].npi) & risk
        post = x[x.npi.isin(ids) & (x.year >= L)]
        ev = set(post[post.biosimilar_share >= 0.5].npi)
        check.append({"class": c, "stratum": strat, "at_risk": len(ids), "events_50pct": len(ev)})
        sub = x[x.npi.isin(ids)].copy(); sub["stratum"] = strat; rows.append(sub)
    p = pc[pc.drug_class == c]
    for y in (2017, 2018, 2019):
        p19 = p[p.year == y].set_index("npi")
    pcc = p.pivot_table(index="npi", columns="year", values="payments_from_originator_maker", aggfunc="sum").reindex(columns=range(2015, 2024)).fillna(0)
    pbs = p[p.year == 2019].set_index("npi")
    base = x[(x.year == L - 1) & x.npi.isin(risk)].set_index("npi")
    dd = pd.DataFrame({"npi": sorted(risk)}).set_index("npi")
    dd["drug_class"] = c; dd["spec"] = x.drop_duplicates("npi").set_index("npi").spec.reindex(dd.index); dd["state"] = x.drop_duplicates("npi").set_index("npi").state_mode.reindex(dd.index)
    dd["base_units"] = base.units_total.reindex(dd.index); dd["base_orig_units"] = base.units_originator.reindex(dd.index)
    dd["pay_orig_2019"] = pcc.reindex(dd.index)[2019].fillna(0)
    dd["pay_orig_avg3"] = pcc.reindex(dd.index)[[2017, 2018, 2019]].mean(axis=1).fillna(0)
    dd["pay_bios_2019"] = pbs.payments_from_biosimilar_makers.reindex(dd.index).fillna(0); dd["pay_other_2019"] = pbs.payments_other.reindex(dd.index).fillna(0)
    dd["placeboA_2019"] = py[py.year == 2019].set_index("npi").placeboA.reindex(dd.index).fillna(0)
    dd["placeboB_2019"] = placeboB.reindex(dd.index).fillna(0)
    for y in range(2018, 2024): dd[f"pay_orig_{y}"] = pcc.reindex(dd.index)[y].fillna(0)
    docs.append(dd.reset_index())
pd.DataFrame(check).to_csv(res_path, index=False)
print(pd.DataFrame(check).to_string(index=False))
exp = {("bevacizumab", "oncology (hem-onc + medical oncology)"): (387, 220), ("rituximab", "oncology (hem-onc + medical oncology)"): (982, 492)}
ok = all(exp[(r["class"], r["stratum"])] == (r["at_risk"], r["events_50pct"]) for r in check if (r["class"], r["stratum"]) in exp)
print("frozen counts match:", ok); print("placebo B payers (count):", len(topB), "| all makers excluded as class makers:", len(class_makers))
if not ok: sys.exit("SAMPLE COUNTS DIFFER FROM THE FREEZE: stopping")
docs = pd.concat(docs); sub = pd.concat(rows)
keep = sub[["npi", "drug_class", "stratum", "year", "units_originator", "units_biosimilar", "units_total", "biosimilar_share"]].copy()
rng = np.random.default_rng(20261127); u = docs.npi.unique(); ids = dict(zip(u, rng.permutation(len(u)) + 1))
docs["id"] = docs.npi.map(ids); keep["id"] = keep.npi.map(ids)
docs = docs.merge(sub.drop_duplicates(["npi", "drug_class"])[["npi", "drug_class", "stratum"]], on=["npi", "drug_class"])
docs.drop(columns="npi").to_csv(out / "doctors.csv", index=False); keep.drop(columns="npi").to_csv(out / "doctor_year.csv", index=False)
print("extract written (anonymous ids):", len(docs), "doctors,", len(keep), "doctor-year rows")
