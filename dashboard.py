import streamlit as st
import pandas as pd
import plotly.express as px

from stocks import STOCKS, DEFAULT_STOCKS
from time_logic import greeting, now, nyse_nasdaq, lse, tse, crypto, dax_six
from sectors import show_top_10_dialog, get_sector_performance
from technical_analysis import get_ta_summary_for_ticker
from vix import render_vix_widget
from styles import apply_custom_css
from data_utils import (
    DEFAULT_NAME,
    load_name,
    save_name,
    normalized_and_clean,
    load_data,
    resolve_ta_horizon,
)
from config import (
    COLOR_MARKET_OPEN,
    COLOR_MARKET_CLOSED,
    HORIZON_MAP,
    DEFAULT_HORIZON,
    SECTOR_PERIOD_MAP,
    DEFAULT_SECTOR_PERIOD,
)

# Page setup
st.set_page_config(
    page_title="Stock Performance Dashboard",
    page_icon=":chart_with_upwards_trend:",
    layout="wide",
)
apply_custom_css()


# Session state, so values survive Streamlit reruns
if "last_clicked_sector" not in st.session_state:
    st.session_state.last_clicked_sector = None
if "name" not in st.session_state:
    st.session_state.name = load_name()
if "edit_mode" not in st.session_state:
    st.session_state.edit_mode = False


header_left, header_right = st.columns([0.75, 0.25], gap="xsmall")

with header_left:
    # Date
    st.markdown(
        f'<p class="date-text">{now.strftime("%A, %B %d, %Y")}</p>',
        unsafe_allow_html=True,
    )
    # Greeting
    st.markdown(
        f"""
        <div class="greeting-container">
            <span class="greeting-text">{greeting},</span>
            <span class="name-text">{st.session_state.name}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if not st.session_state.edit_mode:
        if st.button("✎", key="edit_name", help="Edit name"):
            st.session_state.edit_mode = True
            st.rerun()

    if st.session_state.edit_mode:
        new_name = st.text_input("Name", value=st.session_state.name, label_visibility="collapsed")
        if st.button("✔ Save", key="save_name"):
            st.session_state.name = new_name if new_name.strip() else DEFAULT_NAME
            save_name(st.session_state.name)
            st.session_state.edit_mode = False
            st.rerun()

    # Subtitle
    st.markdown(
        '<p style="color:#888; font-size:1rem; margin:0.3rem;">Market Overview & Portfolio Tracker</p>',
        unsafe_allow_html=True,
    )

    # Exchange status dots
    def dot(color: str, label: str) -> str:
        return f'<span style="color:{color};">●</span> {label}'

    nyse_color    = COLOR_MARKET_OPEN if nyse_nasdaq else COLOR_MARKET_CLOSED
    lse_color     = COLOR_MARKET_OPEN if lse         else COLOR_MARKET_CLOSED
    tse_color     = COLOR_MARKET_OPEN if tse         else COLOR_MARKET_CLOSED
    dax_six_color = COLOR_MARKET_OPEN if dax_six     else COLOR_MARKET_CLOSED
    crypto_color  = COLOR_MARKET_OPEN if crypto      else COLOR_MARKET_CLOSED

    st.markdown(
        f'<p style="font-size:0.9rem; color:#aaa; margin:0.3rem;">'
        f'{dot(nyse_color,"NYSE")} &nbsp;&nbsp;'
        f'{dot(nyse_color,"NASDAQ")} &nbsp;&nbsp;'
        f'{dot(lse_color,"LSE")} &nbsp;&nbsp;'
        f'{dot(tse_color,"TSE")} &nbsp;&nbsp;'
        f'{dot(dax_six_color,"DAX")} &nbsp;&nbsp;'
        f'{dot(dax_six_color,"SIX")} &nbsp;&nbsp;'
        f'{dot(crypto_color,"Crypto")}'
        f'</p>',
        unsafe_allow_html=True,
    )


with header_right:
    render_vix_widget()


# --- Ticker selection & period ---
def stocks_to_str(stocks: list) -> str:
    return ",".join(stocks)


# First run: tickers from the URL or the defaults; afterwards from session state
if "tickers_input" not in st.session_state:
    raw = st.query_params.get("stocks", "")
    st.session_state.tickers_input = raw.split(",") if raw else list(DEFAULT_STOCKS)


cols = st.columns([0.30, 0.70], gap="medium")
top_left_cell = cols[0].container(border=True, height="content", vertical_alignment="center")

with top_left_cell:
    tickers = st.multiselect(
        "Select stocks",
        options=sorted(set(STOCKS) | set(st.session_state.tickers_input)),
        default=st.session_state.tickers_input,
        placeholder="Choose a stock, e.g. NVDA",
        accept_new_options=True,
    )
    selected_horizon = st.pills("Period", options=list(HORIZON_MAP.keys()), default=DEFAULT_HORIZON)
    horizon = str(selected_horizon) if selected_horizon is not None else DEFAULT_HORIZON

tickers = [t.upper() for t in tickers]
st.session_state.tickers_input = tickers

if tickers:
    st.query_params["stocks"] = stocks_to_str(tickers)
else:
    st.query_params.pop("stocks", None)
    top_left_cell.info("Select stocks to compare them", icon=":material/info:")
    st.stop()

right_cell = cols[1].container(border=True, height="stretch", vertical_alignment="center")


# --- Load & clean prices ---
try:
    data = load_data(tuple(tickers), HORIZON_MAP[horizon])
except Exception as e:
    message = str(e) or "Unknown error while loading data."
    if "rate limit" in message.lower() or "429" in message:
        st.warning("Yahoo Finance rate limit reached :(\nPlease try again later.")
        load_data.clear()
        st.stop()
    st.error(f"Error while loading data: {message}")
    st.stop()

normalized, removed_tickers = normalized_and_clean(data)

if removed_tickers:
    st.warning(f"⚠️ Removed because of incomplete data: {', '.join(sorted(removed_tickers))}")
    tickers = list(normalized.columns)

if normalized.empty:
    st.error("No valid data for these stocks and period.")
    st.stop()


# --- Performance metrics: best vs. worst ---
latest_prices = sorted(
    [(float(normalized[t].iat[-1]), t) for t in tickers if t in normalized.columns]  # type: ignore[arg-type]
)  # explicit float() avoids a recurring type issue with numpy scalars

min_val, max_val = latest_prices[0], latest_prices[-1]

bottom_left_cell = cols[0].container(border=True, height="stretch", vertical_alignment="center")
with bottom_left_cell:
    m_cols = st.columns(2, gap="small")
    m_cols[0].metric("Best stock",  max_val[1], delta=f"{(max_val[0]-1)*100:.1f}%")
    m_cols[1].metric("Worst stock", min_val[1], delta=f"{(min_val[0]-1)*100:.1f}%")


# --- Line chart comparing the stocks ---
with right_cell:
    plot_data = normalized.reset_index().melt(
        id_vars=["Date"],
        var_name="Stock",
        value_name="Normalized price",
    )
    fig = px.line(
        plot_data,
        x="Date",
        y="Normalized price",
        color="Stock",
        title="Normalized Stock Performance",
        labels={"Normalized price": "Normalized price (base = 1.0)", "Date": "Date"},
        height=460,
    )
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#aaa"),
        hovermode="x unified",
        margin=dict(l=30, r=30, t=50, b=40),
        xaxis_title="Date",
        yaxis_title="Normalized price",
    )
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": True})


# --- Technical analysis ---
st.divider()
st.header("Technical Analysis")
st.markdown(
    "Key technical indicators for the selected stocks. "
    "Values are based on the daily chart and update automatically."
)

ta_period = resolve_ta_horizon(HORIZON_MAP[horizon])
summary_df = pd.DataFrame(
    [get_ta_summary_for_ticker(t, ta_period) for t in tickers]
).set_index("Ticker")

if summary_df.empty:
    st.warning("No technical indicators could be calculated for the selected stocks.")
else:
    st.dataframe(summary_df, width="stretch")

    first = summary_df.iloc[0]
    metric_cols = st.columns(4)
    metric_cols[0].metric("Ticker",  summary_df.index[0])
    metric_cols[1].metric("RSI 14",  f"{first['RSI 14']}")
    metric_cols[2].metric("Trend",   first["Trend"])
    metric_cols[3].metric("ATR 14",  f"{first['ATR 14']}")


# --- Sector performance ---
st.divider()
st.title("US Sector Performance (S&P 500)")
st.caption("Based on the SPDR Select Sector ETFs (XLK, XLV, XLF, ...).")

sector_period = st.pills("Select period", options=list(SECTOR_PERIOD_MAP.keys()), default=DEFAULT_SECTOR_PERIOD)
if sector_period is None:
    sector_period = DEFAULT_SECTOR_PERIOD

df_perf = get_sector_performance(SECTOR_PERIOD_MAP[sector_period])

if not df_perf.empty:
    df_perf["Weight"] = 1
    fig_tree = px.treemap(
        df_perf,
        path=["Sector"],
        values="Weight",
        color="Performance %",
        color_continuous_scale="RdYlGn",
        color_continuous_midpoint=0,
        custom_data=["Performance %"],
    )
    fig_tree.update_traces(
        texttemplate="<b>%{label}</b><br>%{customdata[0]:.2f}%",
        textposition="middle center",
        textfont_size=16,
    )
    fig_tree.update_layout(margin=dict(t=10, l=10, r=10, b=10), height=500)

    st.caption("💡 Click a sector to see its top 10 companies.")

    event = st.plotly_chart(
        fig_tree,
        width="stretch",
        on_select="rerun",
        key=f"treemap_sector_{sector_period}",
    )

    clicked = (event or {}).get("selection", {}).get("points", [])
    sector  = clicked[0].get("label") if clicked else None

    if sector and st.session_state.last_clicked_sector != sector:
        st.session_state.last_clicked_sector = sector
        show_top_10_dialog(sector)
    elif not sector:
        st.session_state.last_clicked_sector = None
