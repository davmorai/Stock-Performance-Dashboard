"""Shared pytest fixtures.

All tests run offline: Yahoo Finance is blocked by default, and tests that need
market data get it from the CSV files in tests/fixtures/.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import streamlit as st
import yfinance as yf

FIXTURES_DIR = Path(__file__).parent / "fixtures"
OHLCV_FIELDS = ["Open", "High", "Low", "Close", "Volume"]


def _no_network(*args, **kwargs):
    raise RuntimeError("Tests must not call Yahoo Finance. Mock the call or use a fixture.")


@pytest.fixture(autouse=True)
def block_yahoo_finance(monkeypatch):
    """Fail loudly if any test reaches yfinance without mocking it."""
    monkeypatch.setattr(yf, "download", _no_network)
    monkeypatch.setattr(yf, "Ticker", _no_network)
    monkeypatch.setattr(yf, "Tickers", _no_network)


@pytest.fixture(autouse=True)
def block_snapshot_download(monkeypatch):
    """No test may download the real snapshot from GitHub."""
    import urllib.request

    def _no_download(*args, **kwargs):
        raise ConnectionError("Tests must not download from GitHub. Mock urlopen.")

    monkeypatch.setattr(urllib.request, "urlopen", _no_download)


@pytest.fixture(autouse=True)
def clear_streamlit_cache():
    """st.cache_data would otherwise return results from earlier tests."""
    st.cache_data.clear()
    yield
    st.cache_data.clear()


@pytest.fixture(scope="session")
def stock_data() -> pd.DataFrame:
    """Raw sample data: one column per ticker and field, e.g. 'AAPL_Close'."""
    return pd.read_csv(FIXTURES_DIR / "stock_data.csv", parse_dates=["Date"], index_col="Date")


@pytest.fixture(scope="session")
def tickers(stock_data) -> list[str]:
    """Tickers contained in the sample data."""
    return sorted({col.split("_")[0] for col in stock_data.columns})


@pytest.fixture
def close_prices(stock_data, tickers) -> pd.DataFrame:
    """Closing prices, one column per ticker (same shape as data_utils.load_data returns)."""
    df = pd.DataFrame({t: stock_data[f"{t}_Close"] for t in tickers})
    df.columns.name = "Ticker"
    return df


@pytest.fixture
def ohlcv(stock_data):
    """Factory: OHLCV data for one ticker, optionally only the last `rows` rows."""

    def _ohlcv(ticker: str, rows: int | None = None) -> pd.DataFrame:
        df = stock_data[[f"{ticker}_{f}" for f in OHLCV_FIELDS]].copy()
        df.columns = OHLCV_FIELDS
        return df.tail(rows) if rows else df

    return _ohlcv


@pytest.fixture
def yf_download_frame(stock_data, tickers):
    """Factory: data shaped like yf.download() for several tickers (MultiIndex columns)."""

    def _frame(requested: list[str]) -> pd.DataFrame:
        cols = {}
        for t in requested:
            source = t if t in tickers else tickers[0]
            for field in OHLCV_FIELDS:
                cols[(field, t)] = stock_data[f"{source}_{field}"].to_numpy()
        df = pd.DataFrame(cols, index=stock_data.index)
        df.columns = pd.MultiIndex.from_tuples(df.columns, names=["Price", "Ticker"])
        return df

    return _frame


@pytest.fixture(scope="session")
def sector_close() -> pd.DataFrame:
    """Closing prices of the 11 SPDR sector ETFs over 30 trading days."""
    return pd.read_csv(FIXTURES_DIR / "sector_close_30d.csv", parse_dates=["Date"], index_col="Date")


@pytest.fixture
def synthetic_ohlcv():
    """Factory: reproducible OHLCV data with any number of trading days (e.g. for young stocks)."""

    def _synthetic(rows: int, seed: int = 42) -> pd.DataFrame:
        rng = np.random.default_rng(seed)
        close = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, rows)))
        index = pd.bdate_range(end="2026-12-18", periods=rows, name="Date")
        return pd.DataFrame(
            {
                "Open": close * (1 + rng.normal(0, 0.002, rows)),
                "High": close * 1.01,
                "Low": close * 0.99,
                "Close": close,
                "Volume": rng.integers(1_000_000, 5_000_000, rows),
            },
            index=index,
        )

    return _synthetic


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


@pytest.fixture(autouse=True)
def temporary_price_store(tmp_path, monkeypatch):
    """Every test gets its own empty price store; the real data/prices.parquet is never touched."""
    from pipeline import price_store

    monkeypatch.setattr(price_store, "STORE_PATH", tmp_path / "prices.parquet")
    return price_store.STORE_PATH


@pytest.fixture
def stored_prices(temporary_price_store, yf_download_frame, tickers):
    """Factory: write sample prices into the temporary store (optionally only some tickers or rows)."""
    from pipeline.price_store import to_long, write_store_atomically

    def _store(only: list[str] | None = None, until: str | None = None) -> pd.DataFrame:
        chosen = only or tickers
        long = to_long(yf_download_frame(chosen), chosen)
        if until is not None:
            long = long[long["date"] <= pd.Timestamp(until)]
        write_store_atomically(long, temporary_price_store)
        return long

    return _store


@pytest.fixture
def stored_closes(temporary_price_store):
    """Factory: write a wide table of closing prices (date x ticker) into the temporary store."""
    from pipeline.price_store import COLUMNS, write_store_atomically

    def _store(closes: pd.DataFrame) -> None:
        long = closes.rename_axis(index="date", columns="ticker").stack().rename("close").reset_index()
        for col in ["open", "high", "low", "volume"]:
            long[col] = long["close"] if col != "volume" else 0.0
        long["ticker"] = long["ticker"].astype("string")
        write_store_atomically(long[COLUMNS], temporary_price_store)

    return _store
