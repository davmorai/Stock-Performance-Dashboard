
# --- User name (stored per browser) ---
DEFAULT_NAME    = "Visitor"
MAX_NAME_LENGTH = 30

# --- Time zone for date, greeting and market status ---
LOCAL_TIMEZONE = "Europe/Berlin"

# --- Exchanges: display name -> exchange_calendars code ---
# Calendars include time zones, holidays, early closes and lunch breaks.
EXCHANGES = {
    "NYSE":   "XNYS",
    "NASDAQ": "XNAS",
    "LSE":    "XLON",
    "TSE":    "XTKS",
    "DAX":    "XETR",
    "SIX":    "XSWX",
}

# --- VIX ---
VIX_TICKER    = "^VIX"
VIX_MAX_RANGE = 80

VIX_LOW_THRESHOLD      = 15
VIX_MODERATE_THRESHOLD = 25

VIX_COLOR_LOW      = "#4CAF50"
VIX_COLOR_MODERATE = "#FFB300"
VIX_COLOR_HIGH     = "#FF4B4B"

# Background bands of the gauge (darker versions of the colors above)
VIX_BAND_LOW      = "#1e5e42"
VIX_BAND_MODERATE = "#725d1e"
VIX_BAND_HIGH     = "#551d1d"

# --- Market colors (open/closed status) ---
COLOR_MARKET_OPEN   = "#4CAF50"
COLOR_MARKET_CLOSED = "#666666"

# --- Chart periods (display name -> yfinance period) ---
HORIZON_MAP = {
    "5 days":   "5d",
    "1 month":  "1mo",
    "3 months": "3mo",
    "6 months": "6mo",
    "1 year":   "1y",
    "2 years":  "2y",
    "5 years":  "5y",
    "10 years": "10y",
    "20 years": "20y",
    "Max":      "max",
}
DEFAULT_HORIZON = "6 months"

# --- Sector performance periods (display name -> days) ---
SECTOR_PERIOD_MAP = {
    "1 week":   7,
    "1 month":  30,
    "6 months": 180,
    "1 year":   365,
    "5 years":  1825,
}
DEFAULT_SECTOR_PERIOD = "1 month"

# --- Technical analysis ---
# Always loaded independently of the chart period, so indicators have enough history.
TA_PERIOD = "2y"

# Minimum number of daily rows before an indicator is shown (otherwise "n/a")
TA_MIN_ROWS = {
    "RSI 14":    15,
    "ATR 14":    15,
    "EMA 20":    20,
    "BB Width":  20,
    "MACD Diff": 34,
    "EMA 50":    50,
    "EMA 200":   200,
    "Trend":     50,   # compares EMA 20 with EMA 50
}

# --- Local price store ---
PRICE_STORE_PATH = "data/prices.parquet"
# Daily snapshot published by the GitHub Actions workflow (.github/workflows/update-data.yml)
DATA_BRANCH_URL  = "https://raw.githubusercontent.com/davmorai/Stock-Performance-Dashboard/data/prices.parquet"
SPLIT_CHECK_DAYS = 5          # stored days re-fetched on each update to detect splits/dividends
SPLIT_TOLERANCE  = 0.005      # relative close difference (0.5 %) that triggers a full reload

# --- Cache TTL ---
CACHE_TTL_SECTOR = 60 * 60       # 1 hour  (sector data)
CACHE_TTL_VIX    = 10 * 60       # 10 minutes (live VIX value)
CACHE_TTL_HOLDINGS = 24 * 60 * 60  # 1 day (ETF top holdings and company names)
TOP_10_WORKERS   = 5             # parallel requests for market caps in the sector popup
