import os
import pandas as pd
import yfinance as yf
import streamlit as st

from config import NAME_FILE, DATA_DIR, CACHE_TTL_PRICES

DEFAULT_NAME = "Visitor"


# --- Load / save name ---
def load_name() -> str:
    """Load the name from the CSV file; falls back to 'Visitor'."""
    if os.path.exists(NAME_FILE):
        try:
            df = pd.read_csv(NAME_FILE, header=None, encoding="utf-8")
            if not df.empty:
                return str(df.iloc[0, 0])
        except Exception:
            pass
    return DEFAULT_NAME


def save_name(name: str) -> None:
    """Save the name to data/name.csv."""
    os.makedirs(DATA_DIR, exist_ok=True)
    pd.DataFrame([name]).to_csv(NAME_FILE, index=False, header=False, encoding="utf-8")


# --- Load prices ---
@st.cache_data(show_spinner=False, ttl=CACHE_TTL_PRICES)
def load_data(tickers: tuple, period: str) -> pd.DataFrame:
    """
    Load closing prices for a list of tickers.
    Tickers are passed as a tuple because st.cache_data needs hashable arguments.
    """
    tickers_obj = yf.Tickers(" ".join(tickers))
    data = tickers_obj.history(period=period)
    if data is None:
        raise RuntimeError("YFinance returned no data.")
    return data["Close"]  # type: ignore


# --- Period logic ---
def resolve_ta_horizon(period: str) -> str:
    """
    Technical analysis needs enough data points (EMA 200 etc.).
    Raise the 5-day view to 1 month.
    """
    return "1mo" if period == "5d" else period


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
    if x >= 1e12:
        return f"${x/1e12:.2f}T"
    if x >= 1e9:
        return f"${x/1e9:.2f}B"
    return f"${x:,.0f}"


def style_daychange(v: float | str) -> str:
    color = "#00C851" if float(v) > 0 else "#ff4444"
    return f"color: {color}; font-weight: bold;"
