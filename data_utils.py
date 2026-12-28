import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

import pandas as pd
import streamlit as st

from pipeline import price_store
from pipeline.download_store import download_store
from time_logic import get_now, last_completed_session


# --- Price store access ---
@st.cache_data(show_spinner=False)
def _load_store_cached(path: str, modified: float) -> pd.DataFrame:
    """Cached per file version: a new modification time loads the file again."""
    return price_store.load_store(price_store.STORE_PATH)


def get_store() -> pd.DataFrame:
    """The local price store, read from disk only when the file has changed."""
    path = price_store.STORE_PATH
    modified = path.stat().st_mtime if path.exists() else 0.0
    return _load_store_cached(str(path), modified)


@dataclass
class PriceStatus:
    as_of: date | None        # last trading day in the store for the requested tickers
    warning: str | None = None


def seed_store_from_snapshot() -> None:
    """First start without a local store: download the daily snapshot from the `data` branch.

    One file in seconds instead of the full history from Yahoo. Tried once per session;
    if it fails, ensure_prices() simply loads everything from Yahoo as before.
    """
    if not get_store().empty or st.session_state.get("snapshot_attempted"):
        return
    st.session_state["snapshot_attempted"] = True
    try:
        with st.spinner("Downloading price history..."):
            download_store()
    except Exception:
        pass


def ensure_prices(tickers: Iterable[str]) -> PriceStatus:
    """Update the store for tickers that are missing or older than the last completed trading day.

    Each outdated ticker is tried at most once per session and trading day, so an
    unreachable Yahoo Finance does not slow down every click.
    """
    tickers = sorted(set(tickers))
    up_to = last_completed_session(get_now())
    seed_store_from_snapshot()
    stored = price_store.last_dates(get_store())
    attempted = st.session_state.setdefault("price_update_attempted", set())
    outdated = [t for t in tickers if stored.get(t, date.min) < up_to and (t, up_to) not in attempted]

    warning = None
    if outdated:
        attempted.update((t, up_to) for t in outdated)
        try:
            with st.spinner(f"Updating prices for {len(outdated)} ticker(s)..."):
                result = price_store.update_prices(outdated, up_to=up_to)
            not_updated = sorted(t for t in result.failed if t in stored)
            if not_updated:
                warning = f"Could not update {_short_list(not_updated)} from Yahoo Finance. Showing stored data."
        except Exception:
            warning = "Yahoo Finance is unreachable. Showing stored data."

    stored = price_store.last_dates(get_store())
    known = [stored[t] for t in tickers if t in stored]
    return PriceStatus(as_of=max(known) if known else None, warning=warning)


def _short_list(items: list[str], limit: int = 5) -> str:
    """'A, B, C' or 'A, B, C, D, E and 10 more'."""
    if len(items) <= limit:
        return ", ".join(items)
    return f"{', '.join(items[:limit])} and {len(items) - limit} more"


def period_start(period: str, end: pd.Timestamp) -> pd.Timestamp | None:
    """First date of a yfinance-style period ("5d", "6mo", "2y", "max") ending at `end`."""
    match = re.fullmatch(r"(\d+)(d|mo|y)", period)
    if match is None:
        return None  # "max"
    n, unit = int(match[1]), match[2]
    if unit == "d":
        return end - pd.offsets.BDay(n - 1)   # n trading days including `end`
    if unit == "mo":
        return end - pd.DateOffset(months=n)
    return end - pd.DateOffset(years=n)


# --- Load prices ---
def load_data(tickers: tuple, period: str) -> pd.DataFrame:
    """Closing prices from the local store: index = date, one column per ticker."""
    store = get_store()
    if store.empty:
        return pd.DataFrame(columns=list(tickers))
    start = period_start(period, store["date"].max())
    return price_store.read_prices(tickers, start=start, store=store)


# --- Data handling and cleaning ---
def normalized_and_clean(data: pd.DataFrame) -> tuple[pd.DataFrame, set]:
    """
    Clean and normalize price data.

    Steps:
    - Drop columns that are completely empty
    - Drop leading rows without any values (e.g. the first row of 1y data)
    - Drop columns with gaps in the middle or at the end (ticker delisted)
    - Fill remaining gaps with ffill/bfill
    - Normalize: first valid row = 1.0

    Returns:
        normalized  - cleaned, normalized DataFrame
        removed     - set of removed tickers
    """
    before_cols = set(data.columns)

    data_clean = data.dropna(axis=1, how="all")

    if data_clean.empty:
        return data_clean, before_cols

    # Drop leading NaN rows
    first_valid_idx = next(
        (idx for idx in data_clean.index if data_clean.loc[idx].notna().any()),
        None,
    )
    if first_valid_idx is None:
        return pd.DataFrame(), before_cols

    data_clean = data_clean.loc[first_valid_idx:]

    # Keep only columns without gaps, so delisted tickers are removed
    data_valid = data_clean.ffill().bfill()
    complete_cols = data_clean.columns[data_clean.notna().sum() == len(data_clean)]
    data_valid = data_valid[complete_cols]

    removed = before_cols - set(data_valid.columns)

    if data_valid.empty:
        return data_valid, removed

    normalized = data_valid / data_valid.iloc[0]
    return normalized, removed


# --- Helpers for the sector popup ---
def format_marketcap(x: float) -> str:
    if pd.isna(x):
        return "n/a"
    if x >= 1e12:
        return f"${x/1e12:.2f}T"
    if x >= 1e9:
        return f"${x/1e9:.2f}B"
    return f"${x:,.0f}"


def style_daychange(v: float | str) -> str:
    if pd.isna(v):
        return "color: #888;"
    color = "#00C851" if float(v) > 0 else "#ff4444"
    return f"color: {color}; font-weight: bold;"
