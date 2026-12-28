import pandas as pd
import pytest

import technical_analysis
from config import TA_PERIOD
from technical_analysis import (
    build_ta_table,
    compute_ta_indicators,
    format_ta_table,
    get_ta_summary_for_ticker,
    load_ohlcv_data,
)

INDICATOR_COLUMNS = [
    "rsi_14",
    "ema_20",
    "ema_50",
    "ema_200",
    "sma_50",
    "macd",
    "macd_signal",
    "macd_diff",
    "bb_h",
    "bb_l",
    "bb_m",
    "bb_width",
    "atr_14",
    "obv",
]


# --- compute_ta_indicators -------------------------------------------------


def test_compute_ta_indicators_adds_all_indicator_columns(ohlcv):
    result = compute_ta_indicators(ohlcv("NVDA"))

    assert set(INDICATOR_COLUMNS) <= set(result.columns)
    assert len(result) == len(ohlcv("NVDA"))


def test_compute_ta_indicators_values_are_plausible(synthetic_ohlcv):
    result = compute_ta_indicators(synthetic_ohlcv(250))
    latest = result.iloc[-1]

    assert latest[INDICATOR_COLUMNS].notna().all()
    assert 0 <= latest["rsi_14"] <= 100
    assert latest["bb_h"] >= latest["bb_l"]
    assert latest["atr_14"] >= 0


def test_compute_ta_indicators_does_not_invent_values_without_history(synthetic_ohlcv):
    result = compute_ta_indicators(synthetic_ohlcv(100))

    # fillna=False: EMA 200 needs 200 rows, so it stays empty instead of showing a wrong value
    assert result["ema_200"].isna().all()


def test_compute_ta_indicators_does_not_modify_input(ohlcv):
    data = ohlcv("AAPL")
    original = data.copy()

    compute_ta_indicators(data)

    pd.testing.assert_frame_equal(data, original)


def test_compute_ta_indicators_empty_input_returns_empty():
    assert compute_ta_indicators(pd.DataFrame()).empty


# --- get_ta_summary_for_ticker ---------------------------------------------

ALL_FIELDS = ["RSI 14", "MACD Diff", "EMA 20", "EMA 50", "EMA 200", "ATR 14", "BB Width", "Trend"]


def _summary_for_rows(monkeypatch, synthetic_ohlcv, rows: int) -> pd.Series:
    monkeypatch.setattr(technical_analysis, "load_ohlcv_data", lambda ticker, period: synthetic_ohlcv(rows))
    return get_ta_summary_for_ticker("TEST")


@pytest.mark.parametrize(
    ("rows", "missing"),
    [
        pytest.param(30, {"MACD Diff", "EMA 50", "EMA 200", "Trend"}, id="30_rows"),
        pytest.param(60, {"EMA 200"}, id="60_rows_young_stock"),
        pytest.param(250, set(), id="250_rows"),
    ],
)
def test_get_ta_summary_for_ticker_shows_only_indicators_with_enough_history(
    monkeypatch, synthetic_ohlcv, rows, missing
):
    summary = _summary_for_rows(monkeypatch, synthetic_ohlcv, rows)

    assert {f for f in ALL_FIELDS if summary[f] is None} == missing


def test_get_ta_summary_for_ticker_full_history_has_trend(monkeypatch, synthetic_ohlcv):
    summary = _summary_for_rows(monkeypatch, synthetic_ohlcv, 250)

    assert summary["Ticker"] == "TEST"
    assert summary["Trend"] in {"Bullish", "Bearish"}


def test_get_ta_summary_for_ticker_loads_fixed_period_by_default(monkeypatch, synthetic_ohlcv):
    requested = []

    def fake_load(ticker, period):
        requested.append(period)
        return synthetic_ohlcv(250)

    monkeypatch.setattr(technical_analysis, "load_ohlcv_data", fake_load)

    get_ta_summary_for_ticker("TEST")

    assert requested == [TA_PERIOD] == ["2y"]


def test_get_ta_summary_for_ticker_without_data_returns_only_ticker(monkeypatch):
    monkeypatch.setattr(technical_analysis, "load_ohlcv_data", lambda ticker, period: pd.DataFrame())

    summary = get_ta_summary_for_ticker("XYZ")

    assert summary.to_dict() == {"Ticker": "XYZ"}


# --- build_ta_table ---------------------------------------------------------


def _load_with_gaps(synthetic_ohlcv, without_data: set[str]):
    def fake_load(ticker, period):
        return pd.DataFrame() if ticker in without_data else synthetic_ohlcv(250)

    return fake_load


def test_build_ta_table_leaves_out_tickers_without_data(monkeypatch, synthetic_ohlcv):
    monkeypatch.setattr(technical_analysis, "load_ohlcv_data", _load_with_gaps(synthetic_ohlcv, {"BAD"}))

    table, without_data = build_ta_table(["BAD", "AAA", "BBB"])

    assert list(table.index) == ["AAA", "BBB"]
    assert without_data == ["BAD"]
    assert table.notna().all().all()


def test_build_ta_table_all_tickers_without_data_returns_empty(monkeypatch, synthetic_ohlcv):
    monkeypatch.setattr(technical_analysis, "load_ohlcv_data", _load_with_gaps(synthetic_ohlcv, {"X", "Y"}))

    table, without_data = build_ta_table(["X", "Y"])

    assert table.empty
    assert without_data == ["X", "Y"]


# --- load_ohlcv_data (from the local price store) -----------------------------


def test_load_ohlcv_data_reads_period_from_store(stored_prices):
    long = stored_prices(only=["TSLA"])

    result = load_ohlcv_data("TSLA", "1mo")

    assert list(result.columns) == ["Open", "High", "Low", "Close", "Volume"]
    assert result.index.max() == long["date"].max()
    assert result.index.min() >= long["date"].max() - pd.DateOffset(months=1)


def test_load_ohlcv_data_unknown_ticker_returns_empty(stored_prices):
    stored_prices(only=["TSLA"])

    assert load_ohlcv_data("NOPE", "2y").empty


# --- format_ta_table (display) -------------------------------------------------


def test_format_ta_table_shows_missing_values_as_na():
    table = pd.DataFrame(
        [
            {"Ticker": "OLD", "RSI 14": 55.04, "EMA 200": 123.456, "Trend": "Bullish"},
            {"Ticker": "IPO", "RSI 14": 61.0, "EMA 200": None, "Trend": None},
        ]
    ).set_index("Ticker")

    display = format_ta_table(table)

    assert display.loc["OLD"].tolist() == ["55.0", "123.46", "Bullish"]
    assert display.loc["IPO"].tolist() == ["61.0", "n/a", "n/a"]
