import pandas as pd
import pytest

from sectors import get_sector_performance
from stocks import SECTOR_ETFS


def test_get_sector_performance_returns_one_row_per_sector(stored_closes, sector_close):
    stored_closes(sector_close)

    result = get_sector_performance(30)

    assert list(result.columns) == ["Sector", "Performance %"]
    assert set(result["Sector"]) == set(SECTOR_ETFS)


def test_get_sector_performance_computes_change_over_period(stored_closes, sector_close):
    stored_closes(sector_close)

    result = get_sector_performance(7).set_index("Sector")

    xlk = sector_close["XLK"]
    xlk = xlk[xlk.index >= xlk.index.max() - pd.Timedelta(days=7)]
    expected = round((xlk.iloc[-1] / xlk.iloc[0] - 1) * 100, 2)
    assert result.loc["Technology", "Performance %"] == pytest.approx(expected)


def test_get_sector_performance_skips_missing_etf(stored_closes, sector_close):
    stored_closes(sector_close.drop(columns="XLE"))

    result = get_sector_performance(30)

    assert "Energy" not in set(result["Sector"])
    assert len(result) == len(SECTOR_ETFS) - 1


def test_get_sector_performance_empty_store_returns_empty():
    assert get_sector_performance(30).empty
