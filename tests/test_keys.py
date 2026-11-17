import glob
from pathlib import Path

import pandas as pd
import pytest

from opan import qa

RAW = Path(__file__).resolve().parents[1] / "raw/partb_api"


def test_assert_unique_pd_detects_duplicates():
    df = pd.DataFrame({"a": [1, 1, 2], "b": ["x", "x", "y"]})
    with pytest.raises(AssertionError):
        qa.assert_unique_pd(df, ["a", "b"], "toy")
    assert qa.assert_unique_pd(df.drop_duplicates(), ["a", "b"], "toy") == 2


@pytest.mark.skipif(not glob.glob(str(RAW / "*.parquet")), reason="Part B pulls not present")
def test_partb_key_unique_per_year():
    for f in sorted(glob.glob(str(RAW / "partb_class_20*.parquet"))):
        d = pd.read_parquet(f, columns=["Rndrng_NPI", "HCPCS_Cd", "Place_Of_Srvc"])
        qa.assert_unique_pd(d, ["Rndrng_NPI", "HCPCS_Cd", "Place_Of_Srvc"], f)
