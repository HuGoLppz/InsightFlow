import pandas as pd


def test_pandas_lee_un_dataframe():
    df = pd.DataFrame({"a": [1, 2]})
    assert len(df) == 2
