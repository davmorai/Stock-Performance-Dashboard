import streamlit as st
import yfinance as yf
import pandas as pd
from stocks import TOP_10_BY_SECTOR, SECTOR_ETFS
from config import CACHE_TTL_SECTOR
from data_utils import format_marketcap, style_daychange


# --- Sector performance ---
@st.cache_data(ttl=CACHE_TTL_SECTOR)
def get_sector_performance(horizon_days: int) -> pd.DataFrame:
    """ETF performance per sector for a given period in days."""
    tickers = list(SECTOR_ETFS.values())
    raw_data = yf.download(tickers, period=f"{horizon_days}d", progress=False)
    results = []

    if raw_data is not None and "Close" in raw_data:
        data = raw_data["Close"]
        for name, ticker in SECTOR_ETFS.items():
            if ticker in data.columns:
                series = data[ticker].dropna()
                if len(series) > 1:
                    perf = (series.iloc[-1] / series.iloc[0] - 1) * 100
                    results.append({
                        "Sector": name,
                        "Performance %": round(perf, 2),
                    })

    return pd.DataFrame(results)


# --- Top 10 per sector ---
@st.cache_data(ttl=CACHE_TTL_SECTOR, show_spinner="Loading current values...")
def get_top_10_data(sector_name: str) -> pd.DataFrame:
    """Daily change and market cap of the top 10 companies in a sector."""
    if sector_name not in TOP_10_BY_SECTOR:
        return pd.DataFrame()

    tickers = TOP_10_BY_SECTOR[sector_name]
    try:
        raw_data = yf.download(tickers, period="2d", progress=False)
    except Exception:
        return pd.DataFrame()

    results = []
    for ticker in tickers:
        try:
            close = (
                raw_data["Close"][ticker].dropna()  # type: ignore[arg-type]
                if isinstance(raw_data["Close"], pd.DataFrame)  # type: ignore[arg-type]
                else raw_data["Close"].dropna()  # type: ignore[arg-type]
            )
            day_change = (
                (close.iloc[-1] / close.iloc[-2] - 1) * 100
                if len(close) >= 2
                else 0.0
            )
            info = yf.Ticker(ticker).info
            results.append({
                "Ticker":     ticker,
                "Company":    info.get("shortName", ticker),
                "Market Cap": info.get("marketCap", 0),
                "Today %":    day_change,
            })
        except Exception:
            continue

    df = pd.DataFrame(results)
    if not df.empty:
        df = df.sort_values("Market Cap", ascending=False).reset_index(drop=True)
    return df


@st.dialog("🔍 Sector details", width="large")
def show_top_10_dialog(sector: str) -> None:
    """Popup with the top 10 table for the clicked sector."""
    st.write(f"### Top companies in **{sector}**")

    df = get_top_10_data(sector)
    if df.empty:
        st.warning("No data found for this sector.")
        return

    df_display = df.copy()
    df_display["Market Cap"] = df_display["Market Cap"].apply(format_marketcap)

    styled = df_display.style.format({"Today %": "{:+.2f} %"}).map(
        style_daychange,  # type: ignore[arg-type]
        subset=["Today %"],
    )

    st.dataframe(
        styled,
        column_config={
            "Ticker":     st.column_config.TextColumn("Symbol"),
            "Company":    st.column_config.TextColumn("Name"),
            "Market Cap": st.column_config.TextColumn("Market cap"),
            "Today %":    st.column_config.TextColumn("Daily change"),
        },
        hide_index=True,
        width="stretch",
    )
