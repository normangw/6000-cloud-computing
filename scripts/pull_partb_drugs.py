"""Pull ALL Part B drug rows (HCPCS_Drug_Ind=Y) for individual providers for 2023 and 2024 via API (task 5d)."""
import json, time, urllib.request, urllib.parse
from pathlib import Path
import pandas as pd
ROOT=Path.home()/"opan_project"; IDS=json.load(open(ROOT/"scripts/partb_ids.json")); OUT=ROOT/"raw/partb_api_alldrugs"; OUT.mkdir(parents=True,exist_ok=True)
KEEP=["Rndrng_NPI","Rndrng_Prvdr_Type","HCPCS_Cd","HCPCS_Desc","Place_Of_Srvc","Tot_Benes","Tot_Srvcs","Avg_Mdcr_Alowd_Amt"]
def get(u):
    for t in range(6):
        try:
            with urllib.request.urlopen(u,timeout=180) as r: return json.load(r)
        except Exception as e: err=e; time.sleep(3*(t+1))
    raise err
for y in ("2023","2024a"):
    parts=[];off=0
    while True:
        q=urllib.parse.urlencode({"filter[HCPCS_Drug_Ind]":"Y","filter[Rndrng_Prvdr_Ent_Cd]":"I","size":5000,"offset":off})
        page=get(f"https://data.cms.gov/data-api/v1/dataset/{IDS[y]}/data?{q}")
        if page: parts.append(pd.DataFrame(page)[KEEP])
        if len(page)<5000: break
        off+=5000
    d=pd.concat(parts,ignore_index=True)
    for k in ("Tot_Benes","Tot_Srvcs","Avg_Mdcr_Alowd_Amt"): d[k]=pd.to_numeric(d[k],errors="coerce")
    d["year"]=int(y[:4]); d.to_parquet(OUT/f"drugs_ind_{y[:4]}.parquet",index=False); print(y,len(d),flush=True)
