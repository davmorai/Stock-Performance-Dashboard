import pandas as pd
import pytest

import sectors
from sectors import get_sector_performance
from stocks import SECTOR_ETFS


def _as_download(close: pd.DataFrame) -> pd.DataFrame:
    """Wrap closing prices the way yf.download() returns them: ('Close', ticker) columns."""
    df = close.copy()
    df.columns = pd.MultiIndex.from_product([["Close"], df.columns], names=["Price", "Ticker"])
    return df


def test_get_sector_performance_returns_one_row_per_sector(monkeypatch, sector_close):
    monkeypatch.setattr(sectors.yf, "download", lambda *a, **k: _as_download(sector_close))

    result = get_sector_performance(30)

    assert list(result.columns) == ["Sector", "Performance %"]
    assert set(result["Sector"]) == set(SECTOR_ETFS)


def test_get_sector_performance_computes_change_from_first_to_last_close(monkeypatch, sector_close):
    monkeypatch.setattr(sectors.yf, "download", lambda *a, **k: _as_download(sector_close))

    result = get_sector_performance(30).set_index("Sector")

    xlk = sector_close["XLK"]
    expected = round((xlk.iloc[-1] / xlk.iloc[0] - 1) * 100, 2)
    assert result.loc["Technology", "Performance %"] == pytest.approx(expected)


def test_get_sector_performance_skips_missing_etf(monkeypatch, sector_close):
    monkeypatch.setattr(sectors.yf, "download", lambda *a, **k: _as_download(sector_close.drop(columns="XLE")))

    result = get_sector_performance(30)

    assert "Energy" not in set(result["Sector"])
    assert len(result) == len(SECTOR_ETFS) - 1
