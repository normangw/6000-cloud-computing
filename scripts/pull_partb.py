"""Pull Part B by Provider & Service rows for class HCPCS codes via data.cms.gov API.
Run: ~/venv/bin/python -I scripts/pull_partb.py   (from ~/opan_project)
Output: raw/partb_api/partb_class_<year>.parquet (all string->typed), outputs/partb_pull_counts.csv
"""
import json, time, urllib.request, urllib.parse, sys
from pathlib import Path
import pandas as pd

ROOT = Path.home() / "opan_project"
IDS = json.load(open(ROOT / "scripts/partb_ids.json"))
OUT = ROOT / "raw/partb_api"; OUT.mkdir(parents=True, exist_ok=True)
BASE = "https://data.cms.gov/data-api/v1/dataset"

CLASSES = {
 "infliximab":   ("J1745", ["Q5103","Q5104","Q5121"]),
 "trastuzumab":  ("J9355", ["Q5112","Q5113","Q5114","Q5116","Q5117","Q5146"]),
 "bevacizumab":  ("J9035", ["Q5107","Q5118","Q5126","Q5129"]),
 "rituximab":    ("J9312", ["Q5115","Q5119","Q5123"]),
 "filgrastim":   ("J1442", ["Q5101","Q5110","Q5125"]),
 "pegfilgrastim":("J2506", ["Q5108","Q5111","Q5120","Q5122","Q5127","Q5130"]),
}
# Extra legacy originator codes (NOT in the user's list) pulled only to diagnose pre-transition gaps.
EXTRA = {"J2505": "pegfilgrastim (legacy 6 mg originator code)", "J9310": "rituximab (legacy 100 mg originator code)"}
CODES = [c for o, qs in CLASSES.values() for c in [o] + qs] + list(EXTRA)

KEEP = ["Rndrng_NPI","Rndrng_Prvdr_Ent_Cd","Rndrng_Prvdr_Type","Rndrng_Prvdr_State_Abrvtn",
        "Rndrng_Prvdr_RUCA","HCPCS_Cd","HCPCS_Desc","HCPCS_Drug_Ind","Place_Of_Srvc",
        "Tot_Benes","Tot_Srvcs","Avg_Mdcr_Alowd_Amt"]   # RUCA, Desc, Drug_Ind added by me (not personal)

def get(url, tries=5):
    for t in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=120) as r:
                return json.load(r)
        except Exception as e:
            time.sleep(2 * (t + 1))
            err = e
    raise err

def pull(dsid, code):
    rows, off = [], 0
    while True:
        q = urllib.parse.urlencode({"filter[HCPCS_Cd]": code, "size": 5000, "offset": off})
        page = get(f"{BASE}/{dsid}/data?{q}")
        rows += page
        if len(page) < 5000: break
        off += 5000
    return rows

if __name__ == "__main__":
    years = [y for y in IDS if y != "2024b"]
    counts = []
    for y in years:
        yr = int(y[:4]); frames = []
        for c in CODES:
            rows = pull(IDS[y], c)
            counts.append({"year": yr, "hcpcs": c, "rows": len(rows)})
            if rows:
                df = pd.DataFrame(rows)
                frames.append(df[[k for k in KEEP if k in df.columns]])
        d = pd.concat(frames, ignore_index=True)
        for k in ("Tot_Benes","Tot_Srvcs","Avg_Mdcr_Alowd_Amt"): d[k] = pd.to_numeric(d[k], errors="coerce")
        d["year"] = yr
        d.to_parquet(OUT / f"partb_class_{yr}.parquet", index=False)
        print(yr, len(d), flush=True)
    pd.DataFrame(counts).to_csv(ROOT / "outputs/partb_pull_counts.csv", index=False)
