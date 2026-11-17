"""Build analysis-ready Parquet tables. Usage: python scripts/04_build_tables.py [--trial]
--trial writes to data/interim/trial_analysis instead of data/analysis (for debugging while data is still arriving)."""
import argparse, json, time
from opan import build_tables as bt, config
from opan.spark import get_spark

ap = argparse.ArgumentParser(); ap.add_argument("--trial", action="store_true"); a = ap.parse_args()
if a.trial:
    bt.OUT_ROOT = f"{config.base()}/data/interim/trial_analysis"
t0 = time.time(); spark = get_spark("build_tables")
res = bt.build_all(spark); res["seconds"] = round(time.time() - t0, 1)
print(json.dumps(res, indent=2))
