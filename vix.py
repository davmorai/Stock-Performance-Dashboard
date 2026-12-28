from datetime import date

import plotly.graph_objects as go
import streamlit as st
import yfinance as yf

from config import (
    CACHE_TTL_VIX,
    VIX_BAND_HIGH,
    VIX_BAND_LOW,
    VIX_BAND_MODERATE,
    VIX_COLOR_HIGH,
    VIX_COLOR_LOW,
    VIX_COLOR_MODERATE,
    VIX_LOW_THRESHOLD,
    VIX_MAX_RANGE,
    VIX_MODERATE_THRESHOLD,
    VIX_TICKER,
)
from data_utils import get_store

_UNAVAILABLE_STYLE = "color: #aaa; font-size: 0.85rem;"
_TITLE_STYLE = (
    "font-size: 0.75rem; color: #aaa; letter-spacing: 0.15em; text-transform: uppercase; margin-bottom: -5px;"
)
_STATUS_STYLE = "text-align: center; font-weight: 600; font-size: 0.8rem; margin-top: -8px;"


@st.cache_data(ttl=CACHE_TTL_VIX, show_spinner=False)
def fetch_vix_value() -> float | None:
    """Latest VIX value from Yahoo Finance; at most one request per CACHE_TTL_VIX.

    A failed request (None) is cached too, so an unreachable Yahoo does not slow down every click.
    """
    try:
        vix_data = yf.Ticker(VIX_TICKER).history(period="1d")
        if not vix_data.empty:
            return round(float(vix_data["Close"].iloc[-1]), 1)
    except Exception:
        pass
    return None


def stored_vix_close() -> tuple[float, date] | None:
    """Last VIX close from the local price store, used when the live value is unavailable."""
    store = get_store()
    rows = store[store["ticker"] == VIX_TICKER]
    if rows.empty:
        return None
    last = rows.loc[rows["date"].idxmax()]
    return round(float(last["close"]), 1), last["date"].date()


def get_vix_status(vix_value: float) -> tuple[str, str]:
    if vix_value < VIX_LOW_THRESHOLD:
        return "Low", VIX_COLOR_LOW
    if vix_value < VIX_MODERATE_THRESHOLD:
        return "Moderate", VIX_COLOR_MODERATE
    return "High", VIX_COLOR_HIGH


def gauge_steps() -> list[dict]:
    """Colored bands of the gauge, built from the thresholds in config.py."""
    return [
        {"range": [0, VIX_LOW_THRESHOLD], "color": VIX_BAND_LOW},
        {"range": [VIX_LOW_THRESHOLD, VIX_MODERATE_THRESHOLD], "color": VIX_BAND_MODERATE},
        {"range": [VIX_MODERATE_THRESHOLD, VIX_MAX_RANGE], "color": VIX_BAND_HIGH},
    ]


def build_vix_figure(vix_value: float, vix_color: str) -> go.Figure:
    """Build the Plotly gauge figure."""
    fig = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=vix_value,
            number={"font": {"color": "#ffffff", "size": 26}},
            gauge={
                "axis": {"range": [None, VIX_MAX_RANGE], "tickwidth": 1, "tickcolor": "#999"},
                "bar": {"color": vix_color},
                "bgcolor": "#1f2937",
                "borderwidth": 0,
                "steps": gauge_steps(),
            },
            domain={"x": [0, 1], "y": [0, 1]},
        )
    )

    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(t=20, b=10, l=20, r=20),
        height=140,
        width=250,
    )
    return fig


def render_vix_widget() -> None:
    """Render the VIX widget: live value, otherwise the last stored close."""
    vix_value = fetch_vix_value()
    note = None
    if vix_value is None:
        stored = stored_vix_close()
        if stored is None:
            st.markdown(f'<div style="{_UNAVAILABLE_STYLE}">VIX data unavailable</div>', unsafe_allow_html=True)
            return
        vix_value, as_of = stored
        note = f"Last close {as_of:%Y-%m-%d}"

    vix_status, vix_color = get_vix_status(vix_value)
    fig = build_vix_figure(vix_value, vix_color)

    with st.container(border=True):
        st.markdown(
            f'<div style="{_TITLE_STYLE}">VIX Index</div>',
            unsafe_allow_html=True,
        )
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
        st.markdown(
            f'<div style="{_STATUS_STYLE} color: {vix_color};">{vix_status}</div>',
            unsafe_allow_html=True,
        )
        if note:
            st.caption(note)
