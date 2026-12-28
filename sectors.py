from concurrent.futures import ThreadPoolExecutor

import streamlit as st
import yfinance as yf
import pandas as pd
from stocks import TOP_10_BY_SECTOR, SECTOR_ETFS
from config import CACHE_TTL_HOLDINGS, CACHE_TTL_SECTOR, TOP_10_WORKERS
from data_utils import format_marketcap, get_store, style_daychange
from pipeline import price_store


# --- Sector performance ---
def get_sector_performance(horizon_days: int) -> pd.DataFrame:
    """ETF performance per sector over the last `horizon_days` calendar days (from the price store)."""
    store = get_store()
    if store.empty:
        return pd.DataFrame(columns=["Sector", "Performance %"])
    start = store["date"].max() - pd.Timedelta(days=horizon_days)
    closes = price_store.read_prices(SECTOR_ETFS.values(), start=start, store=store)

    results = []
    for name, ticker in SECTOR_ETFS.items():
        series = closes[ticker].dropna()
        if len(series) > 1:
            perf = (series.iloc[-1] / series.iloc[0] - 1) * 100
            results.append({"Sector": name, "Performance %": round(perf, 2)})

    return pd.DataFrame(results, columns=["Sector", "Performance %"])


# --- Top 10 per sector ---
@st.cache_data(ttl=CACHE_TTL_HOLDINGS, show_spinner=False)
def _fetch_top_holdings(etf: str) -> pd.DataFrame:
    """Largest positions of a sector ETF from Yahoo Finance (Ticker, Company, Weight %).

    Raises on failure, so a failed request is not cached for a whole day.
    """
    holdings = yf.Ticker(etf).funds_data.top_holdings
    if holdings is None or holdings.empty:
        raise LookupError(f"No holdings for {etf}")
    df = holdings.reset_index().rename(columns={"Symbol": "Ticker", "Name": "Company"})
    df["Ticker"] = df["Ticker"].str.replace(".", "-", regex=False)  # BRK.B -> BRK-B (Yahoo price symbol)
    df["Weight %"] = df["Holding Percent"] * 100
    return df[["Ticker", "Company", "Weight %"]].drop_duplicates("Ticker").head(10).reset_index(drop=True)


def get_top_holdings(sector_name: str) -> pd.DataFrame:
    """Top holdings of the sector's ETF; the static list in stocks.py if Yahoo is unavailable."""
    try:
        return _fetch_top_holdings(SECTOR_ETFS[sector_name])
    except Exception:
        tickers = TOP_10_BY_SECTOR.get(sector_name, [])
        return pd.DataFrame({"Ticker": tickers, "Company": tickers, "Weight %": float("nan")})


@st.cache_data(ttl=CACHE_TTL_SECTOR, show_spinner=False)
def get_market_caps(tickers: tuple[str, ...]) -> dict[str, float]:
    """Market cap per ticker, fetched in parallel and cached for CACHE_TTL_SECTOR.

    Uses .info as recommended by yfinance (fast_info is deprecated since yfinance 1.x).
    """

    def one(ticker: str) -> tuple[str, float]:
        try:
            return ticker, float(yf.Ticker(ticker).info.get("marketCap", float("nan")))
        except Exception:
            return ticker, float("nan")

    with ThreadPoolExecutor(max_workers=TOP_10_WORKERS) as pool:
        return dict(pool.map(one, tickers))


@st.cache_data(ttl=CACHE_TTL_SECTOR, show_spinner=False)
def get_daily_changes(tickers: tuple[str, ...]) -> dict[str, float]:
    """Change of the last trading day in % per ticker (one request for all tickers)."""
    raw = yf.download(list(tickers), period="5d", auto_adjust=True, progress=False)
    closes = price_store.to_long(raw, list(tickers)).pivot(index="date", columns="ticker", values="close")
    changes = {}
    for ticker in tickers:
        series = closes[ticker].dropna() if ticker in closes else pd.Series(dtype=float)
        changes[ticker] = (series.iloc[-1] / series.iloc[-2] - 1) * 100 if len(series) >= 2 else float("nan")
    return changes


def get_top_10_data(sector_name: str) -> pd.DataFrame:
    """Top 10 companies of a sector with weight, market cap and daily change, sorted by market cap."""
    if sector_name not in SECTOR_ETFS:
        return pd.DataFrame()

    df = get_top_holdings(sector_name)
    if df.empty:
        return df
    tickers = tuple(df["Ticker"])

    caps = get_market_caps(tickers)
    try:
        changes = get_daily_changes(tickers)
    except Exception:
        changes = {}

    df["Market Cap"] = df["Ticker"].map(caps)
    df["Today %"] = df["Ticker"].map(changes).astype(float)
    return df.sort_values("Market Cap", ascending=False, na_position="last").reset_index(drop=True)


@st.dialog("🔍 Sector details", width="large")
def show_top_10_dialog(sector: str) -> None:
    """Popup with the top 10 table for the clicked sector."""
    st.write(f"### Top companies in **{sector}**")

    with st.spinner("Loading current values..."):
        df = get_top_10_data(sector)
    if df.empty:
        st.warning("No data found for this sector.")
        return

    df_display = df.copy()
    df_display["Market Cap"] = df_display["Market Cap"].apply(format_marketcap)

    styled = df_display.style.format(
        {"Weight %": "{:.1f} %", "Today %": "{:+.2f} %"}, na_rep="n/a"
    ).map(
        style_daychange,  # type: ignore[arg-type]
        subset=["Today %"],
    )

    st.dataframe(
        styled,
        column_config={
            "Ticker":     st.column_config.TextColumn("Symbol"),
            "Company":    st.column_config.TextColumn("Name"),
            "Weight %":   st.column_config.TextColumn("ETF weight"),
            "Market Cap": st.column_config.TextColumn("Market cap"),
            "Today %":    st.column_config.TextColumn("Daily change"),
        },
        hide_index=True,
        width="stretch",
    )
    if df["Weight %"].isna().all():
        st.caption("Current ETF holdings unavailable, showing the stored list.")
    else:
        st.caption(f"Largest holdings of {SECTOR_ETFS[sector]} (Yahoo Finance), sorted by market cap.")
