"""A10 Stage 2 data step (docs/spec_freeze_20261126.md, A10 Stage 2). Reuses lines 18-73 of scripts/33_feasibility_counts.py verbatim (same sample,
same baseline-fixed exposure, same pair counts), stops unless 541 / 246 / 621 reproduce, adds Amgen baseline payments and baseline class units, and writes an
ANONYMOUS extract (integer doctor ids, no NPI) outside the repository plus an aggregate counts CSV. Usage: python -I scripts/52_stage2_prepare.py <project_root> <extract_dir>"""
import sys, glob
from pathlib import Path
import numpy as np, pandas as pd
root, exdir = Path(sys.argv[1]).resolve(), Path(sys.argv[2]); exdir.mkdir(parents=True, exist_ok=True)
T, A, I = root / "outputs/tables", root / "data/analysis", root / "data/interim"
out_counts = T / "results_12_stage2_counts_20261129.csv"
if out_counts.exists(): sys.exit(f"{out_counts} exists; refusing to overwrite")
src = open(root / "scripts/33_feasibility_counts.py").read().split("\n")
ns = {"root": root, "T": T, "A": A, "I": I}
exec("import glob\nfrom itertools import combinations\nimport numpy as np\nimport pandas as pd\n" + "\n".join(src[17:73]), ns)   # lines 18-73
s, sA, cA, cA4, cA5, L, M, sh24, pair_counts = (ns[k] for k in ("s", "sA", "cA", "cA4", "cA5", "L", "M", "sh24", "pair_counts"))
fa = pd.read_csv(T / "feasibility_A_20261120.csv")
stored = {k: int(fa[(fa.item.str.startswith(p)) & (fa.subset == "ANY")].rows.iloc[0]) for k, p in (("541", "A(iii)"), ("246", "A(iv)"), ("621", "A(v)"))}
got = {"541": cA["ANY"], "246": cA4["ANY"], "621": cA5["ANY"]}
print("stored", stored, "| reproduced", got)
if stored != got: sys.exit("feasibility counts not reproduced; nothing written")
# baseline-fixed comparable-maturity count (not in the feasibility file)
cA5m = pair_counts(sA, "baseline-fixed comparable maturity", use_base=True, classpairs=True)
# Amgen baseline payments (maker 100000000203) in L_c - 1, per doctor
amg = {}
for y in sorted(set(v - 1 for v in L.values())):
    x = pd.concat([pd.read_parquet(f, columns=["npi", "maker_id", "amount"]) for f in glob.glob(str(I / f"op_class_{y}.parquet/*.parquet"))])
    x = x[x.maker_id.astype(str) == "100000000203"]; amg[y] = x.groupby(x.npi.astype(str)).amount.sum()
s = s.copy(); s["Abase"] = np.log1p([amg[L[c] - 1].get(n, 0.0) for n, c in zip(s.npi, s.drug_class)])
# baseline class units in L_c - 1 (all years, before the year filter)
dd = pd.read_parquet(A / "doctor_class_year_20261120_pb", columns=["npi", "drug_class", "year", "units_total"]); dd["npi"] = dd.npi.astype(str); dd["year"] = dd.year.astype(int)
dd = dd[dd.year == dd.drug_class.map(L) - 1].groupby(["npi", "drug_class"]).units_total.sum().rename("ubase").reset_index()
s = s.merge(dd, on=["npi", "drug_class"], how="left"); s["nobase"] = s.ubase.isna().astype(int); s["lnUbase"] = np.log1p(s.ubase.fillna(0.0))
s["amgen_role"] = np.where(s.drug_class.isin(["filgrastim", "pegfilgrastim"]), "originator", "biosimilar")
s["restricted"] = s.drug_class.isin(["bevacizumab", "trastuzumab", "filgrastim", "pegfilgrastim"]).astype(int)
s["amgen2024"] = (s.drug_class.isin(["filgrastim", "pegfilgrastim"]) & (s.year == 2024)).astype(int)
# identifying doctors for F (Amgen exposure), same rule with Abase in place of Ebase
sF = s[s.n_mk >= 2].copy(); sF["Ebase"] = sF["Abase"]; cF = pair_counts(sF, "F full", use_base=True); cFm = pair_counts(sF, "F restricted", use_base=True, classpairs=True)
ids = {n: i + 1 for i, n in enumerate(sorted(s.npi.unique()))}
ext = s.assign(id=s.npi.map(ids))[["id", "drug_class", "maker", "year", "Y", "Ebase", "Abase", "lnUbase", "nobase", "amgen_role", "restricted", "amgen2024"]]
ext.to_csv(exdir / "stage2_panel.csv", index=False)
rows = [("time-varying E, all pairs (feasibility A(iii))", stored["541"], got["541"]), ("time-varying E, comparable maturity (A(iv))", stored["246"], got["246"]),
        ("baseline-fixed E, all pairs (A(v))", stored["621"], got["621"]), ("baseline-fixed E, comparable maturity (new)", None, cA5m["ANY"]),
        ("baseline-fixed Amgen exposure A, all pairs (new)", None, cF["ANY"]), ("baseline-fixed Amgen exposure A, comparable maturity (new)", None, cFm["ANY"]),
        ("rows in the Stage 2 panel", None, len(ext)), ("doctors in the Stage 2 panel", None, ext.id.nunique()), ("rows excluded as Amgen 2024 outcomes (filgrastim, pegfilgrastim)", None, int(ext.amgen2024.sum()))]
pd.DataFrame(rows, columns=["count", "stored_value", "this_run"]).to_csv(out_counts, index=False)
print(pd.DataFrame(rows, columns=["count", "stored_value", "this_run"]).to_string(index=False)); print("pairs, baseline-fixed comparable maturity:", cA5m, "| F:", cF, cFm)
