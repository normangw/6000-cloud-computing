"""Open Payments years -> interim Parquet + summary tables.
Usage: python scripts/03_openpayments.py --years 2024 2023 [--delete-csv]
Phase A: 2024 (CSV already downloaded in feasibility) and 2023.  Phase B: remaining years, one at a time, CSV deleted after.
"""
import argparse, json, sys, traceback
from opan.openpayments import process_year
from opan.spark import get_spark

ap = argparse.ArgumentParser()
ap.add_argument("--years", type=int, nargs="+", required=True)
ap.add_argument("--delete-csv", action="store_true", help="delete the downloaded CSV after a verified conversion (Phase B)")
a = ap.parse_args()
spark = get_spark("op_years")
for y in a.years:
    try:
        r = process_year(y, spark, keep_csv=not a.delete_csv)
        print("OK", y, json.dumps(r, default=str), flush=True)
    except Exception:
        print("FAILED", y, flush=True); traceback.print_exc(); sys.stdout.flush()
