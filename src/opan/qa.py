"""QA helpers for the analysis tables."""
from __future__ import annotations

from pyspark.sql import DataFrame, functions as F


def assert_unique(df: DataFrame, key: list[str], name: str) -> int:
    """Raise if `key` is not unique in `df`. Returns the row count."""
    n = df.count()
    d = df.select(*key).distinct().count()
    if n != d:
        raise AssertionError(f"{name}: key {key} not unique ({n} rows, {d} distinct keys)")
    return n


def null_share(df: DataFrame) -> dict[str, float]:
    n = df.count()
    if n == 0:
        return {c: 0.0 for c in df.columns}
    row = df.select([F.sum(F.col(c).isNull().cast("int")).alias(c) for c in df.columns]).first()
    return {c: (row[c] or 0) / n for c in df.columns}


def min_value(df: DataFrame, col: str):
    return df.agg(F.min(col)).first()[0]


def assert_unique_pd(df, key: list[str], name: str) -> int:
    """pandas version of assert_unique (small tables, tests)."""
    dup = int(df.duplicated(subset=key).sum())
    if dup:
        raise AssertionError(f"{name}: key {key} has {dup} duplicated rows")
    return len(df)
