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


# --- Top 10 popup --------------------------------------------------------------------

import threading
import time

import yfinance as yf
from streamlit.testing.v1 import AppTest
from sectors import get_daily_changes, get_market_caps, get_top_10_data, get_top_holdings
from stocks import TOP_10_BY_SECTOR

XLK_HOLDINGS = pd.DataFrame(
    {
        "Symbol": ["NVDA", "AAPL", "MSFT", "AVGO", "BRK.B", "AAPL"],
        "Name": ["NVIDIA Corp", "Apple Inc", "Microsoft Corp", "Broadcom Inc", "Berkshire B", "Apple Inc"],
        "Holding Percent": [0.15, 0.14, 0.12, 0.05, 0.01, 0.14],
    }
).set_index("Symbol")


class FakeYahooTicker:
    """yf.Ticker stand-in: ETF holdings and market caps; fails loudly on deprecated fast_info."""

    holdings = XLK_HOLDINGS
    caps = {"NVDA": 4.5e12, "AAPL": 3.9e12, "MSFT": 3.6e12, "AVGO": 1.6e12, "BRK-B": 1.0e12}
    holdings_requests = 0
    cap_requests: list[str] = []
    threads: set[int] = set()

    def __init__(self, symbol):
        self.symbol = symbol

    @property
    def fast_info(self):
        raise AssertionError("fast_info is deprecated in yfinance 1.x")

    @property
    def funds_data(self):
        FakeYahooTicker.holdings_requests += 1
        if FakeYahooTicker.holdings is None:
            raise ConnectionError("Yahoo unreachable")
        return type("FundsData", (), {"top_holdings": FakeYahooTicker.holdings})()

    @property
    def info(self):
        FakeYahooTicker.cap_requests.append(self.symbol)
        FakeYahooTicker.threads.add(threading.get_ident())
        time.sleep(0.05)  # simulated network latency
        return {"marketCap": FakeYahooTicker.caps.get(self.symbol, float("nan"))}


@pytest.fixture
def fake_ticker(monkeypatch, yf_download_frame):
    FakeYahooTicker.holdings = XLK_HOLDINGS
    FakeYahooTicker.holdings_requests = 0
    FakeYahooTicker.cap_requests = []
    FakeYahooTicker.threads = set()
    monkeypatch.setattr(yf, "Ticker", FakeYahooTicker)
    monkeypatch.setattr(yf, "download", lambda tickers, *a, **k: yf_download_frame(list(tickers)))
    return FakeYahooTicker


def test_top_holdings_come_from_the_sector_etf(fake_ticker):
    holdings = get_top_holdings("Technology")

    assert list(holdings.columns) == ["Ticker", "Company", "Weight %"]
    assert list(holdings["Ticker"]) == ["NVDA", "AAPL", "MSFT", "AVGO", "BRK-B"]  # deduplicated, BRK.B -> BRK-B
    assert holdings.loc[0, "Company"] == "NVIDIA Corp"
    assert holdings.loc[0, "Weight %"] == pytest.approx(15.0)


def test_top_holdings_are_cached(fake_ticker):
    get_top_holdings("Technology")
    get_top_holdings("Technology")

    assert fake_ticker.holdings_requests == 1


def test_top_holdings_fall_back_to_stored_list_when_yahoo_fails(fake_ticker):
    fake_ticker.holdings = None

    holdings = get_top_holdings("Energy")

    assert list(holdings["Ticker"]) == TOP_10_BY_SECTOR["Energy"]
    assert holdings["Weight %"].isna().all()


def test_failed_holdings_request_is_not_cached(fake_ticker):
    fake_ticker.holdings = None
    get_top_holdings("Technology")
    fake_ticker.holdings = XLK_HOLDINGS

    holdings = get_top_holdings("Technology")

    assert holdings.loc[0, "Ticker"] == "NVDA"


def test_market_caps_are_fetched_in_parallel(fake_ticker):
    tickers = ("NVDA", "AAPL", "MSFT", "AVGO", "BRK-B")

    started = time.perf_counter()
    caps = get_market_caps(tickers)
    elapsed = time.perf_counter() - started

    assert caps["NVDA"] == 4.5e12
    assert sorted(fake_ticker.cap_requests) == sorted(tickers)
    assert len(fake_ticker.threads) > 1
    assert elapsed < 5 * 0.05  # faster than one request after another


def test_market_caps_are_cached_per_popup(fake_ticker):
    tickers = ("NVDA", "AAPL")

    get_market_caps(tickers)
    get_market_caps(tickers)

    assert len(fake_ticker.cap_requests) == 2  # one per ticker, not per popup opening


def test_daily_changes_from_one_batch_download(fake_ticker, monkeypatch, yf_download_frame):
    calls = []

    def download(tickers, *args, **kwargs):
        calls.append((list(tickers), kwargs.get("period")))
        return yf_download_frame(list(tickers))

    monkeypatch.setattr(yf, "download", download)
    changes = get_daily_changes(("AAPL", "MSFT"))

    closes = yf_download_frame(["AAPL"])[("Close", "AAPL")]
    assert calls == [(["AAPL", "MSFT"], "5d")]
    assert changes["AAPL"] == pytest.approx((closes.iloc[-1] / closes.iloc[-2] - 1) * 100)


def test_top_10_data_sorted_by_market_cap(fake_ticker):
    df = get_top_10_data("Technology")

    assert list(df.columns) == ["Ticker", "Company", "Weight %", "Market Cap", "Today %"]
    assert list(df["Ticker"]) == ["NVDA", "AAPL", "MSFT", "AVGO", "BRK-B"]
    assert df["Today %"].notna().all()


def test_top_10_data_without_daily_changes_still_shows_companies(fake_ticker, monkeypatch):
    def offline(*args, **kwargs):
        raise ConnectionError("offline")

    monkeypatch.setattr(yf, "download", offline)

    df = get_top_10_data("Technology")

    assert len(df) == 5
    assert df["Today %"].isna().all()


def test_top_10_data_unknown_sector_is_empty(fake_ticker):
    assert get_top_10_data("Unknown").empty


def _open_popup():
    from sectors import show_top_10_dialog

    show_top_10_dialog("Technology")


def test_popup_shows_table_and_source(fake_ticker):
    app = AppTest.from_function(_open_popup)
    app.run()

    assert not app.exception
    assert list(app.dataframe[0].value["Ticker"])[:2] == ["NVDA", "AAPL"]
    assert any("Largest holdings of XLK" in c.value for c in app.caption)


def test_popup_says_when_stored_list_is_used(fake_ticker):
    fake_ticker.holdings = None
    app = AppTest.from_function(_open_popup)
    app.run()

    assert not app.exception
    assert any("showing the stored list" in c.value for c in app.caption)
