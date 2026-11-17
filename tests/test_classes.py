import pandas as pd
import pytest

from opan import classes

EXPECTED = {
    "infliximab": ("J1745", {"Q5103", "Q5104", "Q5121"}),
    "trastuzumab": ("J9355", {"Q5112", "Q5114", "Q5116", "Q5117"}),
    "bevacizumab": ("J9035", {"Q5107", "Q5118", "Q5126", "Q5129"}),
    "rituximab": ("J9312", {"Q5115", "Q5119", "Q5123"}),
    "filgrastim": ("J1442", {"Q5101", "Q5110", "Q5125"}),
    "pegfilgrastim": ("J2506", {"Q5108", "Q5111", "Q5120", "Q5122", "Q5127", "Q5130"}),
}


def test_six_classes():
    assert set(classes.lookup().drug_class) == set(EXPECTED)


@pytest.mark.parametrize("cls", list(EXPECTED))
def test_mapping(cls):
    lk = classes.lookup()
    orig, bios = EXPECTED[cls]
    sub = lk[lk.drug_class == cls]
    cur = sub[(sub.product_type == "originator") & ~sub.is_legacy].hcpcs.tolist()
    assert cur == [orig]
    assert set(sub[sub.product_type == "biosimilar"].hcpcs) == bios


def test_each_code_in_one_class_and_dropped_absent():
    lk = classes.lookup()
    assert lk.hcpcs.is_unique
    assert not {"Q5113", "Q5146"} & set(lk.hcpcs)
    assert set(classes.dropped()) == {"Q5113", "Q5146"}


def test_legacy_codes():
    lk = classes.lookup().set_index("hcpcs")
    assert lk.loc["J2505", "drug_class"] == "pegfilgrastim" and lk.loc["J2505", "is_legacy"]
    assert lk.loc["J9310", "drug_class"] == "rituximab" and lk.loc["J9310", "is_legacy"]


def test_unit_conversions():
    assert classes.convert_units(1, "J2505") == 12      # 6 mg -> 12 x 0.5 mg
    assert classes.convert_units(3, "J9310") == 30      # 100 mg -> 10 x 10 mg
    assert classes.convert_units(5, "J2506") == 5
    assert classes.convert_units(7, "Q5101") == 7


def test_pegfilgrastim_flagged_low_confidence():
    lk = classes.lookup()
    assert lk[lk.drug_class == "pegfilgrastim"].low_confidence_prices.all()
    assert not lk[lk.drug_class != "pegfilgrastim"].low_confidence_prices.any()
