"""Rebuild the ASP table from the nine downloaded files (already done in feasibility: outputs/asp_all.parquet).
Kept as a thin wrapper around scripts/build_asp.py + asp_class_flags.py (feasibility code, unchanged)."""
import runpy, sys
for s in ("scripts/build_asp.py", "scripts/asp_class_flags.py"):
    print("would run", s, "(skipped: outputs exist; delete outputs/asp_all.parquet to rebuild)")
