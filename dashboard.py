import html

import pandas as pd
import plotly.express as px
import streamlit as st

from browser_storage import browser_name
from config import (
    COLOR_MARKET_CLOSED,
    COLOR_MARKET_OPEN,
    DEFAULT_HORIZON,
    DEFAULT_NAME,
    DEFAULT_SECTOR_PERIOD,
    HORIZON_MAP,
    MAX_NAME_LENGTH,
    SECTOR_PERIOD_MAP,
    VIX_TICKER,
)
from data_utils import (
    ensure_prices,
    load_data,
    normalized_and_clean,
)
from sectors import get_sector_performance, show_top_10_dialog
from stocks import DEFAULT_STOCKS, SECTOR_ETFS, STOCKS
from styles import apply_custom_css
from technical_analysis import build_ta_table
from time_logic import get_greeting, get_market_status, get_next_change, get_now
from vix import render_vix_widget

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
if "edit_mode" not in st.session_state:
    st.session_state.edit_mode = False

# Name: kept per browser in localStorage. The browser answers after the first run,
# so st.session_state.name stays unset until then (a placeholder is shown meanwhile).
stored_name = browser_name(save=st.session_state.pop("name_to_save", None))
if "name" not in st.session_state and stored_name is not None:
    st.session_state.name = stored_name or DEFAULT_NAME


# Evaluated on every rerun, so date, greeting and market status stay current
now = get_now()
greeting = get_greeting(now)
market_status = get_market_status(now)

header_left, header_right = st.columns([0.75, 0.25], gap="xsmall")

with header_left:
    # Date
    st.markdown(
        f'<p class="date-text">{now.strftime("%A, %B %d, %Y")}</p>',
        unsafe_allow_html=True,
    )
    # Greeting, name and edit button in one row (no line break)
    name = st.session_state.get("name")
    name_html = html.escape(name) if name else "&nbsp;"  # placeholder until the browser answered
    with st.container(horizontal=True, wrap=False, vertical_alignment="center", gap="small", key="greeting_row"):
        st.markdown(
            f'<div class="greeting-container">'
            f'<span class="greeting-text">{greeting},</span>'
            f'<span class="name-text" title="{name_html}">{name_html}</span>'
            f"</div>",
            unsafe_allow_html=True,
            width="content",
        )
        if (
            not st.session_state.edit_mode
            and name
            and st.button("✎", key="edit_name", help="Edit name", type="tertiary")
        ):
            st.session_state.edit_mode = True
            st.rerun()

    if st.session_state.edit_mode:
        with st.container(horizontal=True, wrap=False, vertical_alignment="bottom", gap="small"):
            new_name = st.text_input(
                "Name",
                value="" if name == DEFAULT_NAME else name,
                placeholder="Your name",
                max_chars=MAX_NAME_LENGTH,
                label_visibility="collapsed",
                width=320,
            )
            if st.button("✔ Save", key="save_name"):
                st.session_state.name_to_save = new_name.strip()
                st.session_state.name = new_name.strip() or DEFAULT_NAME
                st.session_state.edit_mode = False
                st.rerun()

    # Subtitle
    st.markdown(
        '<p style="color:#888; font-size:1rem; margin:0.3rem;">Market Overview & Portfolio Tracker</p>',
        unsafe_allow_html=True,
    )

    # Exchange status dots
    def dot(exchange: str, is_open: bool) -> str:
        color = COLOR_MARKET_OPEN if is_open else COLOR_MARKET_CLOSED
        next_change = get_next_change(exchange, now)
        if next_change is None:
            tooltip = "Open 24/7" if is_open else ""
        else:
            verb = "Closes" if is_open else "Opens"
            tooltip = f"{verb} {next_change.strftime('%a %H:%M')}"
        return f'<span title="{tooltip}"><span style="color:{color};">●</span> {exchange}</span>'

    status_dots = " &nbsp;&nbsp;".join(dot(exchange, is_open) for exchange, is_open in market_status.items())
    st.markdown(
        f'<p style="font-size:0.9rem; color:#aaa; margin:0.3rem;">{status_dots}</p>',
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


# --- Load & clean prices (local price store, updated only when outdated) ---
price_status = ensure_prices([*tickers, *SECTOR_ETFS.values(), VIX_TICKER])  # VIX: fallback for the gauge
if price_status.warning:
    st.warning(price_status.warning)

data = load_data(tuple(tickers), HORIZON_MAP[horizon])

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
    m_cols[0].metric("Best stock", max_val[1], delta=f"{(max_val[0] - 1) * 100:.1f}%")
    m_cols[1].metric("Worst stock", min_val[1], delta=f"{(min_val[0] - 1) * 100:.1f}%")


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
    if price_status.as_of:
        st.caption(f"Daily closing prices as of {price_status.as_of:%Y-%m-%d}")


# --- Technical analysis ---
st.divider()
st.header("Technical Analysis")
st.markdown(
    "Key technical indicators for the selected stocks. "
    "Values are based on daily prices of the last 2 years, independent of the chart period."
)

summary_df, tickers_without_data = build_ta_table(tickers)

if tickers_without_data:
    st.warning(f"No price data for technical analysis: {', '.join(tickers_without_data)}")


def fmt(value) -> str:
    return "n/a" if pd.isna(value) else f"{value}"


if summary_df.empty:
    st.warning("No technical indicators could be calculated for the selected stocks.")
else:
    st.dataframe(
        summary_df.style.format(
            {
                "RSI 14": "{:.1f}",
                "MACD Diff": "{:.3f}",
                "EMA 20": "{:.2f}",
                "EMA 50": "{:.2f}",
                "EMA 200": "{:.2f}",
                "ATR 14": "{:.2f}",
                "BB Width": "{:.2f}",
            },
            na_rep="n/a",
        ),
        width="stretch",
    )
    st.caption("n/a = not enough price history for this indicator")

    detail_ticker = st.selectbox("Show details for", options=list(summary_df.index), key="ta_detail_ticker")
    details = summary_df.loc[detail_ticker]
    metric_cols = st.columns(4)
    metric_cols[0].metric("Ticker", detail_ticker)
    metric_cols[1].metric("RSI 14", fmt(details["RSI 14"]))
    metric_cols[2].metric("Trend", fmt(details["Trend"]))
    metric_cols[3].metric("ATR 14", fmt(details["ATR 14"]))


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
    sector = clicked[0].get("label") if clicked else None

    if sector and st.session_state.last_clicked_sector != sector:
        st.session_state.last_clicked_sector = sector
        show_top_10_dialog(sector)
    elif not sector:
        st.session_state.last_clicked_sector = None
