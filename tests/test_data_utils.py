import numpy as np
import pandas as pd
import pytest

import data_utils
from data_utils import format_marketcap, load_data, normalized_and_clean, style_daychange


def _prices(**columns) -> pd.DataFrame:
    index = pd.date_range("2026-01-01", periods=len(next(iter(columns.values()))), freq="D", name="Date")
    return pd.DataFrame(columns, index=index)


# --- normalized_and_clean ---------------------------------------------------

def test_normalized_and_clean_first_row_is_one(close_prices):
    normalized, removed = normalized_and_clean(close_prices)

    assert removed == set()
    assert (normalized.iloc[0] == 1.0).all()


def test_normalized_and_clean_keeps_relative_performance():
    data = _prices(AAA=[100.0, 110.0, 120.0], BBB=[50.0, 25.0, 75.0])

    normalized, _ = normalized_and_clean(data)

    assert normalized["AAA"].tolist() == pytest.approx([1.0, 1.1, 1.2])
    assert normalized["BBB"].tolist() == pytest.approx([1.0, 0.5, 1.5])


def test_normalized_and_clean_all_empty_column_is_removed():
    data = _prices(AAA=[1.0, 2.0, 3.0], EMPTY=[np.nan, np.nan, np.nan])

    normalized, removed = normalized_and_clean(data)

    assert list(normalized.columns) == ["AAA"]
    assert removed == {"EMPTY"}


def test_normalized_and_clean_leading_nan_rows_are_dropped():
    data = _prices(AAA=[np.nan, 10.0, 20.0], BBB=[np.nan, 5.0, 10.0])

    normalized, removed = normalized_and_clean(data)

    assert len(normalized) == 2
    assert removed == set()
    assert normalized["AAA"].tolist() == pytest.approx([1.0, 2.0])


@pytest.mark.parametrize(
    "gappy_values",
    [
        pytest.param([10.0, np.nan, 12.0], id="gap_in_middle"),
        pytest.param([10.0, 11.0, np.nan], id="gap_at_end_delisted"),
    ],
)
def test_normalized_and_clean_ticker_with_gap_is_removed(gappy_values):
    data = _prices(AAA=[1.0, 2.0, 3.0], GAP=gappy_values)

    normalized, removed = normalized_and_clean(data)

    assert list(normalized.columns) == ["AAA"]
    assert removed == {"GAP"}


def test_normalized_and_clean_only_empty_columns_returns_empty():
    data = _prices(AAA=[np.nan, np.nan], BBB=[np.nan, np.nan])

    normalized, removed = normalized_and_clean(data)

    assert normalized.empty
    assert removed == {"AAA", "BBB"}


# --- format_marketcap -------------------------------------------------------

@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (3.456e12, "$3.46T"),
        (1e12, "$1.00T"),
        (999.99e9, "$999.99B"),
        (1e9, "$1.00B"),
        (500_000_000, "$500,000,000"),
        (0, "$0"),
    ],
)
def test_format_marketcap_uses_matching_unit(value, expected):
    assert format_marketcap(value) == expected


# --- style_daychange --------------------------------------------------------

@pytest.mark.parametrize(("value", "color"), [(1.5, "#00C851"), ("0.2", "#00C851"), (-0.3, "#ff4444")])
def test_style_daychange_colors_by_sign(value, color):
    assert style_daychange(value) == f"color: {color}; font-weight: bold;"


# --- load_data (yfinance mocked) -------------------------------------------

class _FakeTickers:
    def __init__(self, result):
        self._result = result

    def history(self, period):
        return self._result


def test_load_data_returns_close_prices(monkeypatch, yf_download_frame):
    frame = yf_download_frame(["AAPL", "MSFT"])
    monkeypatch.setattr(data_utils.yf, "Tickers", lambda symbols: _FakeTickers(frame))

    result = load_data(("AAPL", "MSFT"), "6mo")

    assert list(result.columns) == ["AAPL", "MSFT"]
    pd.testing.assert_series_equal(result["AAPL"], frame[("Close", "AAPL")], check_names=False)


def test_load_data_no_data_raises(monkeypatch):
    monkeypatch.setattr(data_utils.yf, "Tickers", lambda symbols: _FakeTickers(None))

    with pytest.raises(RuntimeError, match="no data"):
        load_data(("AAPL",), "6mo")
