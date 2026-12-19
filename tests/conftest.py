"""Shared pytest fixtures.

All tests run offline: Yahoo Finance is blocked by default, and tests that need
market data get it from the CSV files in tests/fixtures/.
"""
from pathlib import Path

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
