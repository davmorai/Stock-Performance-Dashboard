import pandas as pd
import pytest

import technical_analysis
from technical_analysis import compute_ta_indicators, get_ta_summary_for_ticker, load_ohlcv_data

INDICATOR_COLUMNS = [
    "rsi_14", "ema_20", "ema_50", "ema_200", "sma_50",
    "macd", "macd_signal", "macd_diff",
    "bb_h", "bb_l", "bb_m", "bb_width", "atr_14", "obv",
]


# --- compute_ta_indicators -------------------------------------------------

def test_compute_ta_indicators_adds_all_indicator_columns(ohlcv):
    result = compute_ta_indicators(ohlcv("NVDA"))

    assert set(INDICATOR_COLUMNS) <= set(result.columns)
    assert len(result) == len(ohlcv("NVDA"))


def test_compute_ta_indicators_values_are_complete_and_plausible(ohlcv):
    result = compute_ta_indicators(ohlcv("META"))

    assert result[INDICATOR_COLUMNS].notna().all().all()
    assert result["rsi_14"].between(0, 100).all()
    assert (result["bb_h"] >= result["bb_l"]).all()
    assert (result["atr_14"] >= 0).all()


def test_compute_ta_indicators_does_not_modify_input(ohlcv):
    data = ohlcv("AAPL")
    original = data.copy()

    compute_ta_indicators(data)

    pd.testing.assert_frame_equal(data, original)


def test_compute_ta_indicators_empty_input_returns_empty():
    assert compute_ta_indicators(pd.DataFrame()).empty


# --- get_ta_summary_for_ticker ---------------------------------------------

def test_get_ta_summary_for_ticker_returns_all_fields(monkeypatch, ohlcv):
    monkeypatch.setattr(technical_analysis, "load_ohlcv_data", lambda ticker, period: ohlcv("MSFT"))

    summary = get_ta_summary_for_ticker("MSFT", "1y")

    assert summary["Ticker"] == "MSFT"
    assert list(summary.index) == [
        "Ticker", "RSI 14", "MACD Diff", "EMA 20", "EMA 50", "EMA 200", "ATR 14", "BB Width", "Trend",
    ]
    assert summary["Trend"] in {"Bullish", "Bearish"}


def test_get_ta_summary_for_ticker_without_data_returns_only_ticker(monkeypatch):
    monkeypatch.setattr(technical_analysis, "load_ohlcv_data", lambda ticker, period: pd.DataFrame())

    summary = get_ta_summary_for_ticker("XYZ", "1y")

    assert summary.to_dict() == {"Ticker": "XYZ"}


# --- load_ohlcv_data (yfinance mocked) -------------------------------------

def test_load_ohlcv_data_flattens_yfinance_multiindex(monkeypatch, yf_download_frame):
    monkeypatch.setattr(technical_analysis.yf, "download", lambda *a, **k: yf_download_frame(["TSLA"]))

    result = load_ohlcv_data("TSLA", "1y")

    assert list(result.columns) == ["Open", "High", "Low", "Close", "Volume"]


@pytest.mark.parametrize(
    "download_result",
    [
        pytest.param(None, id="none"),
        pytest.param(pd.DataFrame(), id="empty"),
        pytest.param(pd.DataFrame({"Close": [1.0]}), id="missing_columns"),
    ],
)
def test_load_ohlcv_data_unusable_download_returns_empty(monkeypatch, download_result):
    monkeypatch.setattr(technical_analysis.yf, "download", lambda *a, **k: download_result)

    assert load_ohlcv_data("TSLA", "1y").empty
