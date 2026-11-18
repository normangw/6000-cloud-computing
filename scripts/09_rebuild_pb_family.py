"""Rebuild lookup_manufacturers (Purple Book, strict + same-family rule) and the dependent payment tables into NEW dated folders
(data/analysis/*_20261118_pb). Existing tables are not touched; refuses to overwrite. Run one Spark job at a time.
Usage: python scripts/09_rebuild_pb_family.py"""
import json, time
from opan import build_tables_pb as b
from opan.spark import get_spark

t0 = time.time()
spark = get_spark("rebuild_pb_family")
res = b.rebuild(spark); res["seconds"] = round(time.time() - t0, 1)
print(json.dumps(res, indent=2))
