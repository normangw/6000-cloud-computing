"""Part B full-file quality profile per year (download, profile, delete CSV). Class-code pulls already exist (raw/partb_api).
Usage: OPAN_DRIVER_MEMORY=1g python scripts/01_partb.py --years 2016 2017 ... """
import argparse, json, sys, traceback
from opan.partb import process_year
from opan.spark import get_spark

ap = argparse.ArgumentParser(); ap.add_argument("--years", type=int, nargs="+", required=True); a = ap.parse_args()
spark = get_spark("partb_profile")
for y in a.years:
    try:
        print("OK", y, json.dumps(process_year(y, spark), default=str), flush=True)
    except Exception:
        print("FAILED", y, flush=True); traceback.print_exc(); sys.stdout.flush()
