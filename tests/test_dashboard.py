"""Smoke test: the whole dashboard renders offline with mocked market data."""
from pathlib import Path

import pandas as pd
import pytest
import yfinance as yf
from streamlit.testing.v1 import AppTest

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
