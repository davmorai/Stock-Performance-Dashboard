import importlib

import pandas as pd

from config import TA_MIN_ROWS, TA_PERIOD
from data_utils import get_store, period_start
from pipeline import price_store


def _import_ta_class(module_name: str, class_name: str):
    try:
        module = importlib.import_module(module_name)
        return getattr(module, class_name)
    except ImportError as exc:
        raise ImportError("The technical analysis package 'ta' is required. Run: pip install ta") from exc


def load_ohlcv_data(ticker: str, period: str) -> pd.DataFrame:
    """Daily OHLCV for one ticker from the local price store (empty if not stored)."""
    store = get_store()
    rows = store[store["ticker"] == ticker]
    if rows.empty:
        return pd.DataFrame()
    start = period_start(period, rows["date"].max())
    return price_store.read_ohlcv(ticker, start=start, store=store)


def _ensure_series(series_or_frame):
    if isinstance(series_or_frame, pd.DataFrame):
        return series_or_frame.iloc[:, 0]
    return series_or_frame


def compute_ta_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Add technical indicator columns to an OHLCV DataFrame."""
    if df.empty:
        return df

    df = df.copy()
    df = df.sort_index()
    df = df.ffill().bfill()

    RSIIndicator = _import_ta_class("ta.momentum", "RSIIndicator")
    EMAIndicator = _import_ta_class("ta.trend", "EMAIndicator")
    SMAIndicator = _import_ta_class("ta.trend", "SMAIndicator")
    MACD = _import_ta_class("ta.trend", "MACD")
    BollingerBands = _import_ta_class("ta.volatility", "BollingerBands")
    AverageTrueRange = _import_ta_class("ta.volatility", "AverageTrueRange")
    OnBalanceVolumeIndicator = _import_ta_class("ta.volume", "OnBalanceVolumeIndicator")

    close = _ensure_series(df["Close"])
    high = _ensure_series(df["High"])
    low = _ensure_series(df["Low"])
    volume = _ensure_series(df["Volume"])

    df["rsi_14"] = RSIIndicator(close, window=14, fillna=False).rsi()
    ema_20 = EMAIndicator(close, window=20, fillna=False)
    ema_50 = EMAIndicator(close, window=50, fillna=False)
    ema_200 = EMAIndicator(close, window=200, fillna=False)
    df["ema_20"] = ema_20.ema_indicator()
    df["ema_50"] = ema_50.ema_indicator()
    df["ema_200"] = ema_200.ema_indicator()
    df["sma_50"] = SMAIndicator(close, window=50, fillna=False).sma_indicator()

    macd = MACD(close, window_slow=26, window_fast=12, window_sign=9, fillna=False)
    df["macd"] = macd.macd()
    df["macd_signal"] = macd.macd_signal()
    df["macd_diff"] = macd.macd_diff()

    bb = BollingerBands(close, window=20, window_dev=2, fillna=False)
    df["bb_h"] = bb.bollinger_hband()
    df["bb_l"] = bb.bollinger_lband()
    df["bb_m"] = bb.bollinger_mavg()
    df["bb_width"] = df["bb_h"] - df["bb_l"]

    df["atr_14"] = AverageTrueRange(high, low, close, window=14, fillna=False).average_true_range()
    df["obv"] = OnBalanceVolumeIndicator(close, volume, fillna=False).on_balance_volume()

    return df


def _value_if_enough_rows(name: str, value: float, rows: int, decimals: int) -> float | None:
    """Rounded value, or None if the ticker has less history than the indicator needs."""
    if rows < TA_MIN_ROWS[name] or pd.isna(value):
        return None
    return round(float(value), decimals)


def get_ta_summary_for_ticker(ticker: str, period: str = TA_PERIOD) -> pd.Series:
    """Latest indicator values for one ticker; None where the price history is too short."""
    df = load_ohlcv_data(ticker, period)
    if df.empty:
        return pd.Series({"Ticker": ticker})

    rows = len(df)
    latest = compute_ta_indicators(df).iloc[-1]

    trend = None
    if rows >= TA_MIN_ROWS["Trend"]:
        trend = "Bullish" if latest["ema_20"] > latest["ema_50"] else "Bearish"

    return pd.Series(
        {
            "Ticker": ticker,
            "RSI 14": _value_if_enough_rows("RSI 14", latest["rsi_14"], rows, 1),
            "MACD Diff": _value_if_enough_rows("MACD Diff", latest["macd_diff"], rows, 3),
            "EMA 20": _value_if_enough_rows("EMA 20", latest["ema_20"], rows, 2),
            "EMA 50": _value_if_enough_rows("EMA 50", latest["ema_50"], rows, 2),
            "EMA 200": _value_if_enough_rows("EMA 200", latest["ema_200"], rows, 2),
            "ATR 14": _value_if_enough_rows("ATR 14", latest["atr_14"], rows, 2),
            "BB Width": _value_if_enough_rows("BB Width", latest["bb_width"], rows, 2),
            "Trend": trend,
        }
    )


def build_ta_table(tickers: list[str]) -> tuple[pd.DataFrame, list[str]]:
    """TA summary per ticker (index = ticker) and the tickers that returned no price data."""
    summaries = [get_ta_summary_for_ticker(t) for t in tickers]
    without_data = [s["Ticker"] for s in summaries if len(s) == 1]
    with_data = [s for s in summaries if len(s) > 1]

    if not with_data:
        return pd.DataFrame(), without_data
    return pd.DataFrame(with_data).set_index("Ticker"), without_data


# Display format per column; missing values are shown as "n/a"
TA_DISPLAY_FORMATS = {
    "RSI 14": "{:.1f}",
    "MACD Diff": "{:.3f}",
    "EMA 20": "{:.2f}",
    "EMA 50": "{:.2f}",
    "EMA 200": "{:.2f}",
    "ATR 14": "{:.2f}",
    "BB Width": "{:.2f}",
}


def format_ta_table(table: pd.DataFrame) -> pd.DataFrame:
    """TA table as display text: numbers rounded, missing values as "n/a".

    Streamlit shows missing values as "None" and ignores a Styler's na_rep,
    so the values are formatted here instead.
    """

    def fmt(value, pattern: str) -> str:
        return "n/a" if value is None or pd.isna(value) else pattern.format(value)

    display = table.copy()
    for column in display.columns:
        pattern = TA_DISPLAY_FORMATS.get(column, "{}")
        display[column] = display[column].map(lambda v, p=pattern: fmt(v, p))
    return display
