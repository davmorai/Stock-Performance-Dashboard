"""Smoke test: the whole dashboard renders offline with mocked market data."""
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import pytest
import yfinance as yf
from streamlit.testing.v1 import AppTest

from config import LOCAL_TIMEZONE

DASHBOARD = Path(__file__).parent.parent / "dashboard.py"


@pytest.fixture
def fake_yahoo(monkeypatch, yf_download_frame):
    """Replace every yfinance entry point the app uses with sample data."""

    class FakeTickers:
        def __init__(self, symbols: str):
            self._symbols = symbols.split()

        def history(self, period):
            return yf_download_frame(self._symbols)

    class FakeTicker:
        def __init__(self, symbol: str):
            self.info = {"shortName": symbol, "marketCap": 1e12}

        def history(self, period):
            return pd.DataFrame({"Close": [17.3]})

    def fake_download(tickers, *args, **kwargs):
        return yf_download_frame([tickers] if isinstance(tickers, str) else list(tickers))

    monkeypatch.setattr(yf, "Tickers", FakeTickers)
    monkeypatch.setattr(yf, "Ticker", FakeTicker)
    monkeypatch.setattr(yf, "download", fake_download)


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
    assert '<span title="Opens Thu 01:00">' in html   # TSE closed (09:00 Tokyo = 01:00 Berlin)
    assert '<span title="Open 24/7">' in html         # Crypto


def test_dashboard_ta_values_do_not_change_with_chart_period(fake_yahoo, monkeypatch, yf_download_frame):
    ta_periods = []

    def recording_download(tickers, *args, period=None, **kwargs):
        if isinstance(tickers, str):  # technical analysis loads one ticker at a time
            ta_periods.append(period)
        return yf_download_frame([tickers] if isinstance(tickers, str) else list(tickers))

    monkeypatch.setattr(yf, "download", recording_download)
    app = AppTest.from_file(str(DASHBOARD), default_timeout=60)

    app.run()
    table_default = app.dataframe[0].value.copy()

    app.pills[0].set_value("1 month").run()
    table_one_month = app.dataframe[0].value

    assert not app.exception
    assert set(ta_periods) == {"2y"}
    pd.testing.assert_frame_equal(table_default, table_one_month)
    assert "n/a = not enough price history for this indicator" in [c.value for c in app.caption]
