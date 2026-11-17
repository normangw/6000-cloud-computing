import pandas as pd
ROOT="/home/ubuntu/opan_project/"
CL={"infliximab":("J1745",["Q5103","Q5104","Q5121"]),"trastuzumab":("J9355",["Q5112","Q5113","Q5114","Q5116","Q5117","Q5146"]),
"bevacizumab":("J9035",["Q5107","Q5118","Q5126","Q5129"]),"rituximab":("J9312",["Q5115","Q5119","Q5123"]),
"filgrastim":("J1442",["Q5101","Q5110","Q5125"]),"pegfilgrastim":("J2506",["Q5108","Q5111","Q5120","Q5122","Q5127","Q5130"])}
a=pd.read_parquet(ROOT+"outputs/asp_all.parquet")
n=a.notes_raw.fillna("").str.lower()
a["flag_8pct"]=n.str.contains("8% of reference"); a["flag_amp"]=n.str.contains("amp-based"); a["flag_lesser"]=n.str.contains("lesser of")
a.to_parquet(ROOT+"outputs/asp_all.parquet",index=False)
rows=[]
for c,(o,qs) in CL.items():
    for h in [o]+qs: rows.append((c,h,"originator" if h==o else "biosimilar"))
m=pd.DataFrame(rows,columns=["class","hcpcs","type"])
x=m.merge(a,on="hcpcs",how="left")
pd.set_option("display.width",250); pd.set_option("display.max_colwidth",60)
print("== Description check (latest quarter)")
last=x[x.quarter=="2024Q4"].drop_duplicates("hcpcs")
print(m.merge(last[["hcpcs","short_desc","dosage"]],on="hcpcs",how="left").to_string(index=False))
print("\n== Quarters present per code (of 9)"); print(x.groupby("hcpcs").quarter.nunique().reindex(m.hcpcs).to_string())
x["flag"]=x.apply(lambda r:"8%" if r.flag_8pct else ("AMP" if r.flag_amp else ("LESSER" if r.flag_lesser else ("-" if pd.notna(r.quarter) else "absent"))),axis=1)
pl=x.pivot_table(index=["class","type","hcpcs"],columns="quarter",values="payment_limit",aggfunc="first")
fl=x.pivot_table(index=["class","type","hcpcs"],columns="quarter",values="flag",aggfunc="first")
print("\n== Payment limit per unit"); print(pl.round(3).to_string())
print("\n== Flag by quarter (8% / AMP / LESSER / - none / NaN code absent)"); print(fl.to_string())
pl.to_csv(ROOT+"outputs/asp_class_payment_limits.csv"); fl.to_csv(ROOT+"outputs/asp_class_flags.csv")
print("\n== Flag status changes between quarters")
for k,r in fl.iterrows():
    v=[s for s in r.tolist() if isinstance(s,str)]
    if len(set(v))>1: print(k,list(zip(fl.columns,r.tolist())))
