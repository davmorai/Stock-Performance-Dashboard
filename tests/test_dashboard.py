"""Smoke test: the whole dashboard renders offline with mocked market data."""

from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import pytest
import yfinance as yf
from streamlit.testing.v1 import AppTest

from config import LOCAL_TIMEZONE

DASHBOARD = Path(__file__).parent.parent / "dashboard.py"


def test_dashboard_renders_without_errors(fake_yahoo):
    app = AppTest.from_file(str(DASHBOARD), default_timeout=60)

    app.run()

    assert not app.exception
    assert not app.error
    assert [h.value for h in app.header] == ["Technical Analysis"]
    assert [m.label for m in app.metric][:2] == ["Best stock", "Worst stock"]


def test_dashboard_greeting_updates_on_rerun_without_restart(fake_yahoo, monkeypatch):
    import time_logic

    tz = ZoneInfo(LOCAL_TIMEZONE)
    app = AppTest.from_file(str(DASHBOARD), default_timeout=60)

    monkeypatch.setattr(time_logic, "get_now", lambda: datetime(2026, 12, 16, 8, 0, tzinfo=tz))
    app.run()
    assert "Good morning" in _page_html(app)
    assert "Wednesday, December 16, 2026" in _page_html(app)

    monkeypatch.setattr(time_logic, "get_now", lambda: datetime(2026, 12, 17, 20, 0, tzinfo=tz))
    app.run()
    assert "Good evening" in _page_html(app)
    assert "Thursday, December 17, 2026" in _page_html(app)


def _page_html(app: AppTest) -> str:
    return "\n".join(m.value for m in app.markdown)


def test_dashboard_status_dots_show_next_open_or_close(fake_yahoo, monkeypatch):
    import time_logic

    berlin = ZoneInfo("Europe/Berlin")
    monkeypatch.setattr(time_logic, "get_now", lambda: datetime(2026, 12, 16, 16, 0, tzinfo=berlin))
    app = AppTest.from_file(str(DASHBOARD), default_timeout=60)

    app.run()

    html = _page_html(app)
    assert '<span title="Closes Wed 22:00">' in html  # NYSE open
    assert '<span title="Opens Thu 01:00">' in html  # TSE closed (09:00 Tokyo = 01:00 Berlin)
    assert '<span title="Open 24/7">' in html  # Crypto


def test_dashboard_ta_values_do_not_change_with_chart_period(fake_yahoo, monkeypatch):
    import technical_analysis

    ta_periods = []
    original = technical_analysis.load_ohlcv_data

    def recording_load(ticker, period):
        ta_periods.append(period)
        return original(ticker, period)

    monkeypatch.setattr(technical_analysis, "load_ohlcv_data", recording_load)
    app = AppTest.from_file(str(DASHBOARD), default_timeout=60)

    app.run()
    table_default = app.dataframe[0].value.copy()

    app.pills[0].set_value("1 month").run()
    table_one_month = app.dataframe[0].value

    assert not app.exception
    assert set(ta_periods) == {"2y"}
    pd.testing.assert_frame_equal(table_default, table_one_month)
    assert "n/a = not enough price history for this indicator" in [c.value for c in app.caption]


@pytest.fixture
def first_ticker_without_data(fake_yahoo, monkeypatch, yf_download_frame):
    """Yahoo returns no prices for AAPL (first default ticker)."""

    def download(tickers, *args, **kwargs):
        requested = [tickers] if isinstance(tickers, str) else list(tickers)
        return yf_download_frame([t for t in requested if t != "AAPL"])

    monkeypatch.setattr(yf, "download", download)


def test_dashboard_ta_ticker_without_data_is_listed_and_left_out(first_ticker_without_data):
    app = AppTest.from_file(str(DASHBOARD), default_timeout=60)

    app.run()

    assert not app.exception
    # Reported once (already when loading the chart prices), then left out everywhere
    assert sum("AAPL" in w.value for w in app.warning) == 1
    assert "AAPL" not in app.dataframe[0].value.index
    ta_metrics = [m.value for m in app.metric][2:]
    assert ta_metrics and not any("nan" in str(v).lower() for v in ta_metrics)


def test_dashboard_ta_details_follow_selected_ticker(fake_yahoo):
    app = AppTest.from_file(str(DASHBOARD), default_timeout=60)
    app.run()

    app.selectbox(key="ta_detail_ticker").set_value("NVDA").run()

    assert not app.exception
    assert [m.value for m in app.metric][2] == "NVDA"


def test_dashboard_ta_details_survive_removing_selected_ticker(fake_yahoo):
    app = AppTest.from_file(str(DASHBOARD), default_timeout=60)
    app.run()
    app.selectbox(key="ta_detail_ticker").set_value("NVDA").run()

    app.multiselect[0].unselect("NVDA").run()

    assert not app.exception
    assert [m.value for m in app.metric][2] != "NVDA"


# --- Local price store ------------------------------------------------------------


@pytest.fixture
def counted_yahoo(fake_yahoo, monkeypatch, yf_download_frame, stock_data):
    """Counts Yahoo downloads; 'today' is the evening after the last sample day."""
    import data_utils

    calls = []

    def download(tickers, *args, **kwargs):
        calls.append(tickers)
        return yf_download_frame([tickers] if isinstance(tickers, str) else list(tickers))

    monkeypatch.setattr(yf, "download", download)
    monkeypatch.setattr(data_utils, "last_completed_session", lambda now: stock_data.index.max().date())
    return calls


def test_dashboard_second_start_makes_no_yahoo_request(counted_yahoo):
    AppTest.from_file(str(DASHBOARD), default_timeout=60).run()
    assert counted_yahoo, "first start fills the store"
    counted_yahoo.clear()

    app = AppTest.from_file(str(DASHBOARD), default_timeout=60)  # new session = new start
    app.run()

    assert not app.exception
    assert counted_yahoo == []


def test_dashboard_shows_data_age(counted_yahoo, stock_data):
    app = AppTest.from_file(str(DASHBOARD), default_timeout=60)

    app.run()

    expected = f"Daily closing prices as of {stock_data.index.max():%Y-%m-%d}"
    assert any(c.value.startswith(expected) for c in app.caption)


def test_dashboard_works_offline_with_existing_store(counted_yahoo, monkeypatch, stock_data):
    import data_utils

    AppTest.from_file(str(DASHBOARD), default_timeout=60).run()  # fills the store

    # A new trading day has passed, but Yahoo is unreachable now
    monkeypatch.setattr(data_utils, "last_completed_session", lambda now: date(2099, 1, 2))
    monkeypatch.setattr(yf, "download", lambda *a, **k: pd.DataFrame())
    app = AppTest.from_file(str(DASHBOARD), default_timeout=60)
    app.run()

    assert not app.exception
    assert not app.error
    assert any("Showing stored data" in w.value for w in app.warning)
    assert any(c.value.startswith(f"Daily closing prices as of {stock_data.index.max():%Y-%m-%d}") for c in app.caption)
    assert [m.label for m in app.metric][:2] == ["Best stock", "Worst stock"]


def test_dashboard_requests_vix_once_across_interactions(fake_yahoo, monkeypatch):
    requests = []

    class CountingTicker:
        def __init__(self, symbol):
            self.info = {"shortName": symbol, "marketCap": 1e12}

        def history(self, period):
            requests.append(period)
            return pd.DataFrame({"Close": [17.3]})

    monkeypatch.setattr(yf, "Ticker", CountingTicker)
    app = AppTest.from_file(str(DASHBOARD), default_timeout=60)

    app.run()
    app.pills[0].set_value("1 month").run()
    app.selectbox(key="ta_detail_ticker").set_value("NVDA").run()

    assert not app.exception
    assert len(requests) == 1


def test_dashboard_ta_table_shows_na_instead_of_none(fake_yahoo):
    # Sample data has about 120 trading days: too few for EMA 200
    app = AppTest.from_file(str(DASHBOARD), default_timeout=60)

    app.run()

    table = app.dataframe[0].value
    assert set(table["EMA 200"]) == {"n/a"}
    assert not table.isin(["None", "nan"]).any().any()
