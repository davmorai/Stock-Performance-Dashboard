import pandas as pd
import pytest
import yfinance as yf
from streamlit.testing.v1 import AppTest

import vix
from config import CACHE_TTL_VIX, VIX_MAX_RANGE
from vix import build_vix_figure, fetch_vix_value, gauge_steps, get_vix_status, stored_vix_close


class CountingTicker:
    """Stands in for yf.Ticker and counts VIX history requests."""

    requests = 0
    close = 17.34

    def __init__(self, symbol):
        self.info = {}

    def history(self, period):
        CountingTicker.requests += 1
        if CountingTicker.close is None:
            return pd.DataFrame()
        return pd.DataFrame({"Close": [CountingTicker.close]})


@pytest.fixture
def counting_ticker(monkeypatch):
    CountingTicker.requests = 0
    CountingTicker.close = 17.34
    monkeypatch.setattr(yf, "Ticker", CountingTicker)
    return CountingTicker


# --- fetch_vix_value ----------------------------------------------------------


def test_fetch_vix_value_rounds_latest_close(counting_ticker):
    assert fetch_vix_value() == 17.3


def test_fetch_vix_value_is_cached_within_ttl(counting_ticker):
    fetch_vix_value()
    fetch_vix_value()
    fetch_vix_value()

    assert counting_ticker.requests == 1


def test_fetch_vix_value_failure_is_cached_too(counting_ticker):
    counting_ticker.close = None

    assert fetch_vix_value() is None
    assert fetch_vix_value() is None
    assert counting_ticker.requests == 1


def test_vix_cache_ttl_is_ten_minutes():
    assert CACHE_TTL_VIX == 10 * 60


# --- status and gauge follow config.py -------------------------------------------


@pytest.mark.parametrize(
    ("value", "status"),
    [(14.9, "Low"), (15.0, "Moderate"), (24.9, "Moderate"), (25.0, "High")],
)
def test_get_vix_status_boundaries(value, status):
    assert get_vix_status(value)[0] == status


def test_gauge_steps_follow_config_thresholds(monkeypatch):
    monkeypatch.setattr(vix, "VIX_LOW_THRESHOLD", 12)
    monkeypatch.setattr(vix, "VIX_MODERATE_THRESHOLD", 30)

    assert [step["range"] for step in gauge_steps()] == [[0, 12], [12, 30], [30, VIX_MAX_RANGE]]
    assert get_vix_status(13)[0] == "Moderate"  # status text uses the same thresholds


def test_build_vix_figure_uses_gauge_steps():
    fig = build_vix_figure(20.0, "#FFB300")

    steps = [list(s["range"]) for s in fig.data[0].gauge.steps]
    assert steps == [step["range"] for step in gauge_steps()]


# --- stored fallback --------------------------------------------------------------


def test_stored_vix_close_returns_last_stored_value(stored_closes):
    dates = pd.bdate_range("2026-12-14", periods=3)
    stored_closes(pd.DataFrame({"^VIX": [18.0, 19.04, 21.66]}, index=dates))

    assert stored_vix_close() == (21.7, dates[-1].date())


def test_stored_vix_close_without_data_returns_none():
    assert stored_vix_close() is None


# --- widget ------------------------------------------------------------------------


def _render_widget():
    from vix import render_vix_widget

    render_vix_widget()


def test_widget_shows_stored_close_when_live_value_unavailable(counting_ticker, stored_closes):
    counting_ticker.close = None
    stored_closes(pd.DataFrame({"^VIX": [26.0]}, index=pd.bdate_range("2026-12-24", periods=1)))

    app = AppTest.from_function(_render_widget)
    app.run()

    assert not app.exception
    assert any("High" in m.value for m in app.markdown)
    assert [c.value for c in app.caption] == ["Last close 2026-12-24"]


def test_widget_without_any_data_says_unavailable(counting_ticker):
    counting_ticker.close = None

    app = AppTest.from_function(_render_widget)
    app.run()

    assert any("VIX data unavailable" in m.value for m in app.markdown)
