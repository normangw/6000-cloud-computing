"""Fail loudly, before any Spark job, if a path used by scripts 01-05 does not resolve or an input is missing."""
import os
from pathlib import Path
import pytest
from opan import config

INPUT_KEYS = ["partb_class", "partb_drugs", "asp_all"]


def test_base_exists():
    assert Path(config.base()).is_dir(), f"base missing: {config.base()} (set OPAN_BASE?)"


@pytest.mark.parametrize("key", INPUT_KEYS)
def test_inputs_exist(key):
    p = Path(config.path(key))
    assert p.exists(), f"missing input for '{key}': {p}"


def test_dirs_resolve_and_raw_exists():
    for k in ["raw", "interim", "analysis", "tables", "figures", "docs"]:
        assert config.path(k).startswith(config.base()), k
    assert Path(config.path("raw")).is_dir(), f"missing: {config.path('raw')}"


def test_class_npis_and_op_2024_exist():
    for p in [Path(config.path("interim")) / "class_npis.parquet",
              Path(config.path("interim")) / "op_2024" / "full.parquet"]:
        assert p.exists(), f"missing: {p}"


def test_op_2023_csv_complete_or_parquet_present():
    """If the 2023 CSV is on disk it must be the complete one; it was deleted on 2026-11-18 after the Parquet was verified."""
    from opan import openpayments as op
    f = op.dirs(2023)["csv"] / "OP_DTL_GNRL_PGYR2023_P06302026_06032026.csv"
    if f.exists():
        assert f.stat().st_size == 8_231_891_293, f"2023 CSV incomplete: {f.stat().st_size} bytes"
    else:
        assert op.dirs(2023)["full"].exists(), f"2023 CSV and 2023 Parquet both missing: {f}, {op.dirs(2023)['full']}"


def test_override_default_unchanged(monkeypatch):
    monkeypatch.delenv("OPAN_BASE", raising=False)
    assert config.base() == "/home/ubuntu/opan_project"


def test_paths_s3_file_selectable(monkeypatch):
    """configs/paths_s3.yaml loads, and OPAN_PATHS selects it; default stays 'paths'."""
    monkeypatch.delenv("OPAN_PATHS", raising=False)
    assert config.paths_name() == "paths"
    monkeypatch.setenv("OPAN_PATHS", "paths_s3")
    monkeypatch.delenv("OPAN_BASE", raising=False)
    assert config.paths_name() == "paths_s3"
    assert config.base() == "/home/ubuntu/6000-cloud-computing"      # mode: local in the committed file
    assert not config.is_s3()
