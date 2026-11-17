"""Descriptive EDA. Usage: python scripts/05_eda.py [section ...]  (inventory partb drug asp op manuf joins preview scaling)"""
import sys, json
from opan import eda
S = {"inventory": eda.inventory, "partb": eda.partb_quality, "drug": eda.drug_classes, "asp": eda.asp, "op": eda.openpayments,
     "manuf": eda.manufacturers, "joins": eda.joins, "preview": eda.outcome_preview, "scaling": eda.scaling}
for k in (sys.argv[1:] or list(S)):
    try:
        r = S[k](); print("OK", k, flush=True)
        if k == "op": print(json.dumps(r["nlp"], indent=1), r["years"])
    except Exception as e:
        import traceback; print("FAILED", k, repr(e)); traceback.print_exc()
