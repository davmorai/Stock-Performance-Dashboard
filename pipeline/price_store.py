"""Local price store: one Parquet file with daily prices of all tickers in long format.

Columns: date, ticker, open, high, low, close, volume (prices adjusted for splits/dividends).

`update_prices()` keeps the file current with as few Yahoo Finance requests as possible:
- new tickers: full history once
- known tickers: only the missing days, plus the last few stored days to detect adjustments
- if those stored days changed (split or dividend adjustment), the ticker is reloaded completely
"""
from __future__ import annotations

import os
from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import pandas as pd
import yfinance as yf

from config import PRICE_STORE_PATH, SPLIT_CHECK_DAYS, SPLIT_TOLERANCE

COLUMNS = ["date", "ticker", "open", "high", "low", "close", "volume"]
PRICE_FIELDS = ["open", "high", "low", "close", "volume"]

# Read at call time, so tests can point it to a temporary file
STORE_PATH = Path(PRICE_STORE_PATH)

# fetch(tickers, start) -> long DataFrame with COLUMNS; start=None means full history
FetchFn = Callable[[list[str], date | None], pd.DataFrame]


@dataclass
class UpdateResult:
    """What an update did; useful for logging and for messages in the app."""

    fetched: list[str] = field(default_factory=list)    # tickers that got new rows
    reloaded: list[str] = field(default_factory=list)   # full reload (new or adjusted history)
    up_to_date: list[str] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)     # no data returned
    requests: int = 0


# --- Reading ----------------------------------------------------------------

def _empty_store() -> pd.DataFrame:
    df = pd.DataFrame({col: pd.Series(dtype="float64") for col in COLUMNS})
    df["date"] = pd.Series(dtype="datetime64[ns]")
    df["ticker"] = pd.Series(dtype="string")
    return df[COLUMNS]


def load_store(path: Path | None = None) -> pd.DataFrame:
    """Whole store as long DataFrame (empty if the file does not exist yet)."""
    path = Path(path or STORE_PATH)
    if not path.exists():
        return _empty_store()
    return pd.read_parquet(path)


def last_dates(store: pd.DataFrame) -> dict[str, date]:
    """Last stored trading day per ticker."""
    if store.empty:
        return {}
    return {t: d.date() for t, d in store.groupby("ticker")["date"].max().items()}


def read_prices(
    tickers: Iterable[str],
    start: pd.Timestamp | None = None,
    field: str = "close",
    store: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """One price field as wide table: index = date, one column per ticker.

    Tickers without data appear as empty columns, so callers can report them.
    """
    tickers = list(tickers)
    store = load_store() if store is None else store
    rows = store[store["ticker"].isin(tickers)]
    if start is not None:
        rows = rows[rows["date"] >= start]
    wide = rows.pivot(index="date", columns="ticker", values=field).reindex(columns=tickers)
    wide.index.name = "Date"
    wide.columns.name = "Ticker"
    return wide.sort_index()


def read_ohlcv(ticker: str, start: pd.Timestamp | None = None, store: pd.DataFrame | None = None) -> pd.DataFrame:
    """OHLCV for one ticker with capitalized columns (Open, High, Low, Close, Volume)."""
    store = load_store() if store is None else store
    rows = store[store["ticker"] == ticker]
    if start is not None:
        rows = rows[rows["date"] >= start]
    df = rows.set_index("date")[PRICE_FIELDS].sort_index()
    df.columns = [c.capitalize() for c in PRICE_FIELDS]
    df.index.name = "Date"
    return df


# --- Fetching from Yahoo Finance ---------------------------------------------

def fetch_from_yahoo(tickers: list[str], start: date | None) -> pd.DataFrame:
    """Daily adjusted prices for several tickers in one request, as long DataFrame."""
    kwargs = {"period": "max"} if start is None else {"start": start.isoformat()}
    raw = yf.download(
        tickers, interval="1d", auto_adjust=True, group_by="column", progress=False, threads=True, **kwargs
    )
    return to_long(raw, tickers)


def to_long(raw: pd.DataFrame | None, tickers: list[str]) -> pd.DataFrame:
    """Convert yf.download output (columns: field, or (field, ticker)) to long format."""
    if raw is None or raw.empty:
        return _empty_store()

    frames = []
    for ticker in tickers:
        if isinstance(raw.columns, pd.MultiIndex):
            if ticker not in raw.columns.get_level_values(-1):
                continue
            part = raw.xs(ticker, axis=1, level=-1)
        else:
            part = raw
        part = part.rename(columns=str.lower).reindex(columns=PRICE_FIELDS)
        part = part.dropna(subset=["close"])
        if part.empty:
            continue
        part = part.reset_index().rename(columns={part.index.name or "index": "date"})
        part.columns = ["date", *PRICE_FIELDS]
        part.insert(1, "ticker", ticker)
        frames.append(part)

    if not frames:
        return _empty_store()
    long = pd.concat(frames, ignore_index=True)
    long["date"] = pd.to_datetime(long["date"]).dt.tz_localize(None).dt.normalize()
    long["ticker"] = long["ticker"].astype("string")
    return long[COLUMNS]


# --- Updating -----------------------------------------------------------------

def _history_was_adjusted(stored: pd.DataFrame, fetched: pd.DataFrame) -> bool:
    """True if overlapping closes differ by more than SPLIT_TOLERANCE (split/dividend adjustment)."""
    overlap = stored.merge(fetched, on="date", suffixes=("_stored", "_fetched"))
    if overlap.empty:
        return False
    diff = (overlap["close_fetched"] / overlap["close_stored"] - 1).abs()
    return bool((diff > SPLIT_TOLERANCE).any())


def write_store_atomically(store: pd.DataFrame, path: Path) -> None:
    """Write to a temporary file first, then replace: the store is never half-written."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    store.to_parquet(tmp, index=False)
    os.replace(tmp, path)


def update_prices(
    tickers: Iterable[str],
    up_to: date,
    fetch: FetchFn = fetch_from_yahoo,
    path: Path | None = None,
) -> UpdateResult:
    """Bring the given tickers up to date until `up_to` (the last completed trading day).

    Rows after `up_to` are not stored: an unfinished trading day would change later.
    """
    path = Path(path or STORE_PATH)
    tickers = sorted(set(tickers))
    store = load_store(path)
    stored_last = last_dates(store)
    result = UpdateResult()

    # 1) Decide what to fetch: full history for new tickers, recent days for known ones
    new = [t for t in tickers if t not in stored_last]
    starts: dict[date, list[str]] = defaultdict(list)
    for t in tickers:
        if t in new:
            continue
        if stored_last[t] >= up_to:
            result.up_to_date.append(t)
            continue
        recent = store.loc[store["ticker"] == t, "date"].nlargest(SPLIT_CHECK_DAYS)
        starts[recent.min().date()].append(t)

    fetched_parts = []
    to_reload = list(new)

    # 2) Incremental fetch, one request per start date
    for start, group in sorted(starts.items()):
        fetched = fetch(group, start)
        result.requests += 1
        for t in group:
            rows = fetched[fetched["ticker"] == t]
            rows = rows[rows["date"].dt.date <= up_to]
            if rows.empty:
                result.failed.append(t)
            elif _history_was_adjusted(store[store["ticker"] == t], rows):
                to_reload.append(t)
            else:
                fetched_parts.append(rows)
                result.fetched.append(t)

    # 3) Full history for new tickers and adjusted ones (one request)
    if to_reload:
        fetched = fetch(sorted(to_reload), None)
        result.requests += 1
        for t in sorted(to_reload):
            rows = fetched[(fetched["ticker"] == t) & (fetched["date"].dt.date <= up_to)]
            if rows.empty:
                result.failed.append(t)
                continue
            store = store[store["ticker"] != t]  # replace the whole history
            fetched_parts.append(rows)
            result.reloaded.append(t)

    # 4) Merge, deduplicate (newest wins) and write
    if fetched_parts:
        parts = [p for p in [store, *fetched_parts] if not p.empty]
        merged = pd.concat(parts, ignore_index=True)
        merged = (
            merged.drop_duplicates(subset=["date", "ticker"], keep="last")
            .sort_values(["ticker", "date"])
            .reset_index(drop=True)
        )
        write_store_atomically(merged[COLUMNS], path)

    return result
