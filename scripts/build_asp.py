"""Parse the 9 ASP pricing CSVs (cp1252, header on line 9) into outputs/asp_all.parquet/csv.  Run: ~/venv/bin/python -I scripts/build_asp.py"""
import glob, re
from pathlib import Path
import pandas as pd
ROOT = Path.home()/"opan_project"
Q = {"october-2022":"2022Q4","january-2023":"2023Q1","april-2023":"2023Q2","july-2023":"2023Q3","october-2023":"2023Q4",
     "january-2024":"2024Q1","april-2024":"2024Q2","july-2024":"2024Q3","october-2024":"2024Q4"}
frames=[]
for k,q in Q.items():
    f=glob.glob(str(ROOT/f"raw/asp_{k}/*.csv"))[0]
    d=pd.read_csv(f,skiprows=8,encoding="cp1252",dtype=str)
    d=d.rename(columns={"HCPCS Code":"hcpcs","Short Description":"short_desc","HCPCS Code Dosage":"dosage","Payment Limit":"payment_limit","Notes":"notes_raw"})
    d=d[["hcpcs","short_desc","dosage","payment_limit","notes_raw"]].dropna(subset=["hcpcs"])
    d["payment_limit"]=pd.to_numeric(d["payment_limit"],errors="coerce"); d["quarter"]=q; d["source_file"]=Path(f).name
    frames.append(d)
a=pd.concat(frames,ignore_index=True)
a["hcpcs"]=a["hcpcs"].str.strip()
a.to_parquet(ROOT/"outputs/asp_all.parquet",index=False); a.to_csv(ROOT/"outputs/asp_all.csv",index=False)
print(a.groupby("quarter").size())
