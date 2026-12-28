from datetime import date

import numpy as np
import pandas as pd
import pytest
import streamlit as st

import data_utils
from data_utils import (
    ensure_prices,
    format_marketcap,
    load_data,
    normalized_and_clean,
    period_start,
    style_daychange,
)
from pipeline import price_store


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


# --- period_start --------------------------------------------------------------

END = pd.Timestamp("2026-12-18")  # Friday


@pytest.mark.parametrize(
    ("period", "expected"),
    [
        ("5d", pd.Timestamp("2026-12-14")),  # 5 trading days incl. the end date
        ("1mo", pd.Timestamp("2026-11-18")),
        ("6mo", pd.Timestamp("2026-06-18")),
        ("2y", pd.Timestamp("2024-12-18")),
        ("max", None),
    ],
)
def test_period_start(period, expected):
    assert period_start(period, END) == expected


# --- load_data (from the local price store) --------------------------------------


def test_load_data_returns_closes_for_period(stored_prices):
    long = stored_prices(only=["AAPL", "MSFT"])

    result = load_data(("AAPL", "MSFT"), "1mo")

    assert list(result.columns) == ["AAPL", "MSFT"]
    assert result.index.max() == long["date"].max()
    assert result.index.min() >= long["date"].max() - pd.DateOffset(months=1)


def test_load_data_empty_store_returns_empty_columns():
    result = load_data(("AAPL",), "6mo")

    assert result.empty
    assert list(result.columns) == ["AAPL"]


# --- ensure_prices ---------------------------------------------------------------


class _FakeUpdate:
    def __init__(self, failed=(), raises=False):
        self.calls, self.failed, self.raises = [], list(failed), raises

    def __call__(self, tickers, up_to):
        self.calls.append((sorted(tickers), up_to))
        if self.raises:
            raise ConnectionError("offline")
        return price_store.UpdateResult(failed=self.failed)


@pytest.fixture
def after_last_stored_day(monkeypatch, stored_prices):
    """Store holds sample data; 'now' is the evening after its last day, so the store is up to date."""
    long = stored_prices(only=["AAPL", "MSFT"])
    last = long["date"].max()
    monkeypatch.setattr(data_utils, "last_completed_session", lambda now: last.date())
    st.session_state.clear()
    return last.date()


def test_ensure_prices_up_to_date_makes_no_update(monkeypatch, after_last_stored_day):
    update = _FakeUpdate()
    monkeypatch.setattr(price_store, "update_prices", update)

    status = ensure_prices(["AAPL", "MSFT"])

    assert update.calls == []
    assert status.as_of == after_last_stored_day
    assert status.warning is None


def test_ensure_prices_updates_only_missing_or_outdated(monkeypatch, after_last_stored_day):
    update = _FakeUpdate()
    monkeypatch.setattr(price_store, "update_prices", update)

    ensure_prices(["AAPL", "NEW"])

    assert update.calls == [(["NEW"], after_last_stored_day)]


def test_ensure_prices_tries_each_ticker_once_per_session(monkeypatch, after_last_stored_day):
    update = _FakeUpdate(failed=["NEW"])
    monkeypatch.setattr(price_store, "update_prices", update)

    ensure_prices(["NEW"])
    ensure_prices(["NEW"])

    assert len(update.calls) == 1


def test_ensure_prices_offline_keeps_stored_data_and_warns(monkeypatch, after_last_stored_day):
    monkeypatch.setattr(data_utils, "last_completed_session", lambda now: date(2099, 1, 2))
    monkeypatch.setattr(price_store, "update_prices", _FakeUpdate(raises=True))

    status = ensure_prices(["AAPL"])

    assert status.as_of == after_last_stored_day
    assert "unreachable" in status.warning


def test_ensure_prices_failed_update_of_stored_ticker_warns(monkeypatch, after_last_stored_day):
    monkeypatch.setattr(data_utils, "last_completed_session", lambda now: date(2099, 1, 2))
    monkeypatch.setattr(price_store, "update_prices", _FakeUpdate(failed=["AAPL"]))

    status = ensure_prices(["AAPL"])

    assert "Could not update AAPL" in status.warning


@pytest.mark.parametrize(
    ("items", "expected"),
    [
        (["A", "B"], "A, B"),
        (list("ABCDEFG"), "A, B, C, D, E and 2 more"),
    ],
)
def test_short_list(items, expected):
    assert data_utils._short_list(items) == expected


def test_format_marketcap_missing_value():
    assert format_marketcap(float("nan")) == "n/a"


def test_style_daychange_missing_value_is_grey():
    assert style_daychange(float("nan")) == "color: #888;"
