"""Local price store: incremental updates, deduplication, split detection, atomic writes.

Yahoo Finance is replaced by FakeYahoo, which serves made-up prices and records every request.
"""

from datetime import date

import numpy as np
import pandas as pd
import pytest

from pipeline import price_store
from pipeline.price_store import load_store, read_ohlcv, read_prices, to_long, update_prices

LAST_DAY = date(2026, 12, 18)  # Friday


class FakeYahoo:
    """Serves daily prices per ticker and records each request as (tickers, start)."""

    def __init__(self, tickers: list[str], days: int = 300, end: date = LAST_DAY):
        self.dates = pd.bdate_range(end=end, periods=days)
        self.prices = {t: self._series(seed) for seed, t in enumerate(tickers)}
        self.calls: list[tuple[list[str], date | None]] = []

    def _series(self, seed: int) -> pd.Series:
        rng = np.random.default_rng(seed)
        return pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.01, len(self.dates)))), index=self.dates)

    def split(self, ticker: str, ratio: float) -> None:
        """Simulate a split: Yahoo now serves the whole past adjusted by `ratio`."""
        self.prices[ticker] = self.prices[ticker] / ratio

    def __call__(self, tickers: list[str], start: date | None) -> pd.DataFrame:
        self.calls.append((list(tickers), start))
        frames = []
        for t in tickers:
            close = self.prices.get(t)
            if close is None:
                continue
            if start is not None:
                close = close[close.index.date >= start]
            frames.append(
                pd.DataFrame(
                    {
                        "date": close.index,
                        "ticker": t,
                        "open": close,
                        "high": close * 1.01,
                        "low": close * 0.99,
                        "close": close,
                        "volume": 1_000_000.0,
                    }
                )
            )
        if not frames:
            return price_store._empty_store()
        df = pd.concat(frames, ignore_index=True)
        df["ticker"] = df["ticker"].astype("string")
        return df


def _store_until(yahoo: FakeYahoo, tickers: list[str], until: date) -> None:
    """Fill the store with history up to `until` (as if the last update ran that day)."""
    update_prices(tickers, up_to=until, fetch=yahoo)
    yahoo.calls.clear()


def _rows(ticker: str) -> pd.DataFrame:
    store = load_store()
    return store[store["ticker"] == ticker]


# --- New tickers ---------------------------------------------------------------


def test_new_ticker_gets_full_history_in_one_request():
    yahoo = FakeYahoo(["AAA", "BBB"])

    result = update_prices(["AAA", "BBB"], up_to=LAST_DAY, fetch=yahoo)

    assert yahoo.calls == [(["AAA", "BBB"], None)]
    assert sorted(result.reloaded) == ["AAA", "BBB"]
    assert len(_rows("AAA")) == len(yahoo.dates)


def test_unknown_ticker_is_reported_as_failed():
    yahoo = FakeYahoo(["AAA"])

    result = update_prices(["AAA", "NOPE"], up_to=LAST_DAY, fetch=yahoo)

    assert result.failed == ["NOPE"]
    assert set(load_store()["ticker"]) == {"AAA"}


# --- Incremental updates ---------------------------------------------------------


def test_up_to_date_store_makes_no_request():
    yahoo = FakeYahoo(["AAA", "BBB"])
    _store_until(yahoo, ["AAA", "BBB"], LAST_DAY)

    result = update_prices(["AAA", "BBB"], up_to=LAST_DAY, fetch=yahoo)

    assert yahoo.calls == []
    assert result.requests == 0
    assert sorted(result.up_to_date) == ["AAA", "BBB"]


def test_only_missing_days_are_fetched():
    yahoo = FakeYahoo(["AAA"])
    _store_until(yahoo, ["AAA"], date(2026, 12, 15))  # Tuesday, 3 days behind
    stored_dates = sorted(_rows("AAA")["date"])

    result = update_prices(["AAA"], up_to=LAST_DAY, fetch=yahoo)

    # Request starts at the 5th-last stored day (overlap for split detection), not at the beginning
    assert yahoo.calls == [(["AAA"], stored_dates[-5].date())]
    assert result.fetched == ["AAA"]
    assert _rows("AAA")["date"].max().date() == LAST_DAY
    assert len(_rows("AAA")) == len(yahoo.dates)


def test_tickers_with_same_start_share_one_request():
    yahoo = FakeYahoo(["AAA", "BBB", "CCC"])
    _store_until(yahoo, ["AAA", "BBB", "CCC"], date(2026, 12, 15))

    update_prices(["AAA", "BBB", "CCC"], up_to=LAST_DAY, fetch=yahoo)

    assert len(yahoo.calls) == 1
    assert yahoo.calls[0][0] == ["AAA", "BBB", "CCC"]


def test_overlapping_days_are_not_duplicated():
    yahoo = FakeYahoo(["AAA"])
    _store_until(yahoo, ["AAA"], date(2026, 12, 15))

    update_prices(["AAA"], up_to=LAST_DAY, fetch=yahoo)

    store = load_store()
    assert not store.duplicated(subset=["date", "ticker"]).any()


def test_unfinished_trading_day_is_not_stored():
    yahoo = FakeYahoo(["AAA"], end=date(2026, 12, 21))  # Yahoo already has Monday's partial bar

    update_prices(["AAA"], up_to=LAST_DAY, fetch=yahoo)

    assert _rows("AAA")["date"].max().date() == LAST_DAY


# --- Split / dividend detection --------------------------------------------------


def test_split_reloads_only_the_affected_ticker():
    yahoo = FakeYahoo(["AAA", "BBB"])
    _store_until(yahoo, ["AAA", "BBB"], date(2026, 12, 15))
    yahoo.split("AAA", ratio=2)

    result = update_prices(["AAA", "BBB"], up_to=LAST_DAY, fetch=yahoo)

    assert result.reloaded == ["AAA"]
    assert result.fetched == ["BBB"]
    assert yahoo.calls[-1] == (["AAA"], None)  # full history only for AAA
    np.testing.assert_allclose(_rows("AAA")["close"].to_numpy(), yahoo.prices["AAA"].to_numpy())


def test_small_difference_below_tolerance_is_no_split():
    yahoo = FakeYahoo(["AAA"])
    _store_until(yahoo, ["AAA"], date(2026, 12, 15))
    yahoo.prices["AAA"] = yahoo.prices["AAA"] * 1.001  # 0.1 %, e.g. rounding

    result = update_prices(["AAA"], up_to=LAST_DAY, fetch=yahoo)

    assert result.reloaded == []
    assert result.fetched == ["AAA"]


# --- Writing ---------------------------------------------------------------------


def test_failed_fetch_leaves_existing_store_untouched():
    yahoo = FakeYahoo(["AAA"])
    _store_until(yahoo, ["AAA"], date(2026, 12, 15))
    before = load_store()

    def broken_fetch(tickers, start):
        raise ConnectionError("Yahoo unreachable")

    with pytest.raises(ConnectionError):
        update_prices(["AAA"], up_to=LAST_DAY, fetch=broken_fetch)

    pd.testing.assert_frame_equal(load_store(), before)
    assert not list(price_store.STORE_PATH.parent.glob("*.tmp"))


# --- Reading ---------------------------------------------------------------------


def test_read_prices_returns_wide_closes_with_empty_column_for_missing_ticker():
    yahoo = FakeYahoo(["AAA", "BBB"])
    _store_until(yahoo, ["AAA", "BBB"], LAST_DAY)

    wide = read_prices(["AAA", "NOPE"], start=pd.Timestamp("2026-12-01"))

    assert list(wide.columns) == ["AAA", "NOPE"]
    assert wide.index.min() >= pd.Timestamp("2026-12-01")
    assert wide["NOPE"].isna().all()


def test_read_ohlcv_has_capitalized_columns():
    yahoo = FakeYahoo(["AAA"])
    _store_until(yahoo, ["AAA"], LAST_DAY)

    df = read_ohlcv("AAA")

    assert list(df.columns) == ["Open", "High", "Low", "Close", "Volume"]
    assert len(df) == len(yahoo.dates)


# --- Converting yfinance output ------------------------------------------------------


def test_to_long_converts_yfinance_multiindex(yf_download_frame):
    raw = yf_download_frame(["AAPL", "MSFT"])

    long = to_long(raw, ["AAPL", "MSFT", "NOPE"])

    assert list(long.columns) == price_store.COLUMNS
    assert set(long["ticker"]) == {"AAPL", "MSFT"}
    assert len(long) == 2 * len(raw)


def test_to_long_empty_download_returns_empty():
    assert to_long(pd.DataFrame(), ["AAPL"]).empty
