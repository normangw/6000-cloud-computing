"""Drug-class lookup built from configs/classes.yaml."""
from __future__ import annotations

import pandas as pd

from . import config


def lookup() -> pd.DataFrame:
    """One row per HCPCS code: drug_class, product_type, brand_name, unit_multiplier, is_legacy."""
    cfg = config.load("classes")["classes"]
    rows = []
    for cls, spec in cfg.items():
        for kind, key in (("originator", "originator"), ("biosimilar", "biosimilars")):
            for p in spec[key]:
                rows.append({
                    "hcpcs": p["hcpcs"], "drug_class": cls, "product_type": kind,
                    "brand_name": p["brand"], "unit_multiplier": float(p.get("unit_multiplier", 1)),
                    "is_legacy": bool(p.get("legacy", False)), "billing_unit": spec["unit"],
                    "low_confidence_prices": bool(spec.get("low_confidence_prices", False)),
                })
    return pd.DataFrame(rows)


def dropped() -> dict:
    return config.load("classes")["dropped"]


def convert_units(units: float, hcpcs: str) -> float:
    """Convert units billed under `hcpcs` to the class's current billing unit."""
    lk = lookup().set_index("hcpcs")
    return units * lk.loc[hcpcs, "unit_multiplier"]


def codes(include_legacy: bool = True) -> list[str]:
    lk = lookup()
    return lk[lk.is_legacy.eq(False) | include_legacy].hcpcs.tolist()


def brand_lookup() -> pd.DataFrame:
    """brand_name (lower case) -> drug_class, product_type (for payment-name checks)."""
    lk = lookup()[["brand_name", "drug_class", "product_type"]].drop_duplicates()
    lk["brand_lc"] = lk.brand_name.str.lower()
    return lk
