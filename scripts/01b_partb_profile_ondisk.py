"""Profile Part B full-file CSVs that are ALREADY on disk (raw/partb_full_<year>/), without downloading or deleting.
Usage: python scripts/01b_partb_profile_ondisk.py 2022 2023 2024   (one Spark job at a time)"""
import sys, time, json, traceback
from pathlib import Path
from opan import config
from opan.partb import profile_year
from opan.spark import get_spark

spark = get_spark("partb_profile_ondisk")
for y in map(int, sys.argv[1:]):
    try:
        csvs = list((Path(config.base()) / "raw" / f"partb_full_{y}").glob("*.csv"))
        assert len(csvs) == 1, f"{y}: expected one CSV, found {csvs}"
        t0 = time.time()
        r = profile_year(y, spark, csvs[0])
        print("OK", y, round(time.time() - t0, 1), "s", json.dumps(r, default=str)[:300], flush=True)
    except Exception:
        print("FAILED", y, flush=True); traceback.print_exc(); sys.stdout.flush()
