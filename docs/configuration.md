# Configuration

All settings live in [`config.py`](../config.py); ticker lists and sector ETFs live in [`stocks.py`](../stocks.py). Changing a value there changes the app and, where relevant, the tests that check it.

## User name

| Setting | Default | Description |
|---|---|---|
| `DEFAULT_NAME` | `"Visitor"` | Name shown until the user saves one |
| `MAX_NAME_LENGTH` | `30` | Maximum length of the name input |

## Time and exchanges

| Setting | Default | Description |
|---|---|---|
| `LOCAL_TIMEZONE` | `"Europe/Berlin"` | Time zone for date, greeting and next open/close times |
| `EXCHANGES` | NYSE `XNYS`, NASDAQ `XNAS`, LSE `XLON`, TSE `XTKS`, DAX `XETR`, SIX `XSWX` | Display name → [exchange_calendars](https://github.com/gerrymanoim/exchange_calendars) code |
| `COLOR_MARKET_OPEN` | `#4CAF50` | Color of the status dot when an exchange is open |
| `COLOR_MARKET_CLOSED` | `#666666` | Color of the status dot when an exchange is closed |

## VIX gauge

| Setting | Default | Description |
|---|---|---|
| `VIX_TICKER` | `"^VIX"` | Yahoo symbol of the VIX |
| `VIX_MAX_RANGE` | `80` | Upper end of the gauge |
| `VIX_LOW_THRESHOLD` | `15` | Below: "Low" (green); end of the green band |
| `VIX_MODERATE_THRESHOLD` | `25` | Below: "Moderate" (yellow); end of the yellow band; above: "High" |
| `VIX_COLOR_LOW` / `_MODERATE` / `_HIGH` | `#4CAF50` / `#FFB300` / `#FF4B4B` | Bar and status text colors |
| `VIX_BAND_LOW` / `_MODERATE` / `_HIGH` | `#1e5e42` / `#725d1e` / `#551d1d` | Background colors of the gauge bands |
| `CACHE_TTL_VIX` | 10 min | How long the live VIX value is reused |

## Chart and sector periods

| Setting | Default | Description |
|---|---|---|
| `HORIZON_MAP` | `5 days` … `Max` | Display name → yfinance-style period for the performance chart |
| `DEFAULT_HORIZON` | `"6 months"` | Period selected on start |
| `SECTOR_PERIOD_MAP` | `1 week` (7) … `5 years` (1825) | Display name → calendar days for the sector heatmap |
| `DEFAULT_SECTOR_PERIOD` | `"1 month"` | Sector period selected on start |

## Technical analysis

| Setting | Default | Description |
|---|---|---|
| `TA_PERIOD` | `"2y"` | Price history used for indicators, independent of the chart period |
| `TA_MIN_ROWS` | RSI/ATR 15, EMA 20/BB 20, MACD 34, EMA 50/Trend 50, EMA 200 200 | Minimum trading days per indicator; fewer → `n/a` |

## Price store and pipeline

| Setting | Default | Description |
|---|---|---|
| `PRICE_STORE_PATH` | `"data/prices.parquet"` | Location of the local price store |
| `DATA_BRANCH_URL` | raw URL of `prices.parquet` on the `data` branch | Snapshot downloaded on first start and by `pipeline.download_store` |
| `SPLIT_CHECK_DAYS` | `5` | Stored days re-fetched on each update to detect adjustments |
| `SPLIT_TOLERANCE` | `0.005` (0.5 %) | Close difference that triggers a full reload of a ticker |

## Sector popup

| Setting | Default | Description |
|---|---|---|
| `CACHE_TTL_HOLDINGS` | 1 day | How long ETF top holdings and company names are reused |
| `CACHE_TTL_SECTOR` | 1 hour | How long market caps and daily changes are reused |
| `TOP_10_WORKERS` | `5` | Parallel requests for market caps |

## Ticker lists (`stocks.py`)

| Name | Description |
|---|---|
| `STOCKS` | Tickers offered in the stock selection (any other ticker can be typed in) |
| `DEFAULT_STOCKS` | Selection on first start (Magnificent 7) |
| `SECTOR_ETFS` | Sector name → SPDR Select Sector ETF |
| `TOP_10_BY_SECTOR` | Fallback Top 10 per sector when ETF holdings cannot be loaded; exactly 10 unique tickers per sector, each ticker in one sector only (checked by `tests/test_stocks.py`) |

## Theme

Colors and fonts of the Streamlit theme are set in [`.streamlit/config.toml`](../.streamlit/config.toml); additional CSS lives in `styles.py`.
