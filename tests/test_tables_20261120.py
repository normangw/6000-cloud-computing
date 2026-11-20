"""Regression tests for the 2026-11-20 rebuild (Open Payments 2015-2024, ASP 2021, Purple Book family rule).
They read the analysis tables and skip when a table is not on this machine. Run with the project environment (. ./env.sh)."""
from pathlib import Path

import pandas as pd
import pytest

from opan import config

A = Path(config.base()) / "data/analysis"
NEW = "20261120_pb"
OLD = "20261118_pb"


def read(name, **kw):
    p = A / name
    if not p.exists():
        pytest.skip(f"{p} not on this machine")
    return pd.read_parquet(p, **kw)


def test_asp_2021_added_and_original_unchanged():
    new, old = read(f"asp_quarterly_{NEW}"), read("asp_quarterly")
    assert list(new.columns) == list(old.columns)
    assert set(new.quarter) - set(old.quarter) == {"2021Q1", "2021Q2", "2021Q3", "2021Q4"}
    key = ["hcpcs", "quarter"]
    same = new[new.quarter.isin(old.quarter)].sort_values(key).reset_index(drop=True)[list(old.columns)]
    assert same.equals(old.sort_values(key).reset_index(drop=True))
    assert not new[new.quarter.str.startswith("2021")].flag_8pct.any(), "no 8% flag before the October 2022 rule"
    assert not new.duplicated(key).any()


def test_payments_years_and_2019_2024_unchanged():
    new, old = read(f"payments_doctor_year_{NEW}"), read(f"payments_doctor_year_{OLD}")
    assert sorted(new.year.astype(int).unique()) == list(range(2015, 2025))
    cols = [c for c in old.columns if c not in ("npi", "year")]
    a = old[old.year >= 2019].sort_values(["npi", "year"]).reset_index(drop=True)
    b = new[new.year >= 2019].sort_values(["npi", "year"]).reset_index(drop=True)
    assert len(a) == len(b)
    assert (a[["npi", "year"]].values == b[["npi", "year"]].values).all()
    for c in cols:
        if c == "top_nature_of_payment":
            continue
        if pd.api.types.is_numeric_dtype(a[c]):
            assert ((a[c] - b[c]).abs().fillna(0) < 1e-6).all(), c
        else:
            assert (a[c].fillna("") == b[c].fillna("")).all(), c
    # top_nature_of_payment: identical wherever the top payment type is unique; where two types tie on dollars, the label is arbitrary,
    # so both the old and the new label must be one of the tied types (known tie-break issue, docs/eda_log.md 2026-11-20)
    diff = a.top_nature_of_payment.fillna("") != b.top_nature_of_payment.fillna("")
    if diff.any():
        import glob
        base = Path(config.base()) / "data/interim"
        for y in sorted(set(a.loc[diff, "year"].astype(int))):
            f = glob.glob(str(base / f"op_class_{y}.parquet/*.parquet"))
            if not f:
                pytest.skip(f"op_class_{y} not on this machine")
            op = pd.concat([pd.read_parquet(x, columns=["npi", "nature", "amount"]) for x in f])
            op["npi"] = op.npi.astype(str)
            sel = a.loc[diff & (a.year == y)]
            s_ = op[op.npi.isin(sel.npi)].groupby(["npi", "nature"]).amount.sum().reset_index()
            top = s_.groupby("npi").amount.transform("max")
            tied = s_[(s_.amount - top).abs() < 1e-9].groupby("npi").nature.apply(set)
            for i in sel.index:
                npi = sel.at[i, "npi"]
                assert len(tied[npi]) >= 2, "labels differ but the top payment type is unique"
                assert a.at[i, "top_nature_of_payment"] in tied[npi] and b.at[i, "top_nature_of_payment"] in tied[npi]


def test_prior_year_exposure_covers_outcome_years_2016_2024():
    d = read(f"doctor_class_year_{NEW}", columns=["npi", "drug_class", "year", "payments_prior_year_available", "payments_prior_year_total"])
    d["year"] = d.year.astype(int)
    avail = d.groupby("year").payments_prior_year_available.all()
    assert list(avail[avail].index) == list(range(2016, 2025))
    assert d[d.year <= 2015].payments_prior_year_total.isna().all(), "null, not zero, where the prior year is missing"
    assert d[d.payments_prior_year_available].payments_prior_year_total.notna().all()


def test_sensitivity_never_below_main():
    d = read(f"doctor_class_year_{NEW}", columns=["payments_prior_year_from_biosimilar_makers", "payments_prior_year_from_biosimilar_makers_incl_partners"]).dropna()
    assert (d.iloc[:, 1] >= d.iloc[:, 0] - 1e-6).all()


def test_lookup_main_roles_and_partner_flag():
    lk = read(f"lookup_manufacturers_{NEW}")
    assert not lk.duplicated(["maker_id", "drug_class"]).any()
    main = lk[~lk.partner_added]
    assert set(main.role) <= {"originator", "biosimilar"}
    assert set(lk[lk.partner_added].role) == {"biosimilar"}
    amgen = main[main.maker_name == "Amgen Inc."].set_index("drug_class").role.to_dict()
    assert amgen == {"filgrastim": "originator", "pegfilgrastim": "originator", "bevacizumab": "biosimilar", "infliximab": "biosimilar",
                     "rituximab": "biosimilar", "trastuzumab": "biosimilar"}


def test_design2_flag_unchanged_in_product_year():
    py = read("product_year")
    t = py[py.design2_treated == True].groupby("drug_class").hcpcs.nunique().to_dict()  # noqa: E712
    assert t == {"bevacizumab": 4, "filgrastim": 2, "infliximab": 2, "rituximab": 3, "trastuzumab": 4}
    assert py[py.drug_class == "pegfilgrastim"].design2_treated.isna().all()
    assert py[py.product_type == "originator"].design2_treated.isna().all()
    assert sorted(py[py.design2_treated == False].hcpcs.unique()) == ["Q5104", "Q5125"]  # noqa: E712


def test_open_payments_2015_same_columns_as_2019():
    base = Path(config.base()) / "data/interim"
    import pyarrow.parquet as pq
    import glob
    cols = {}
    for y in (2015, 2019):
        f = glob.glob(str(base / f"op_{y}/full.parquet/*.parquet"))
        if not f:
            pytest.skip(f"op_{y} not on this machine")
        cols[y] = pq.ParquetFile(f[0]).schema_arrow.names
    assert cols[2015] == cols[2019] and len(cols[2015]) == 31


def test_launch_year_table():
    p = Path(config.base()) / "outputs/tables/launch_year_by_code_20261120.csv"
    if not p.exists():
        pytest.skip("launch table not on this machine")
    t = pd.read_csv(p)
    assert len(t) == 23 and t.hcpcs.is_unique
    assert t.first_year_11plus_doctors.notna().sum() == 22
