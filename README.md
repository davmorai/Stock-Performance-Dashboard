# Stock Performance Dashboard

[![Tests](https://github.com/davmorai/Stock-Performance-Dashboard/actions/workflows/tests.yml/badge.svg)](https://github.com/davmorai/Stock-Performance-Dashboard/actions/workflows/tests.yml)

A personal stock market dashboard built with Streamlit — featuring portfolio tracking, sector heatmaps, technical analysis, and real-time market data via yfinance.

---

## Features

**Portfolio Tracker**
- Compare multiple stocks over customizable time horizons (5 days to max.)
- Normalized performance chart (base = 1.0) for fair comparison
- Best/worst performer metrics at a glance
- Persistent ticker selection via URL query params

**Market Overview**
- Personalized greeting with editable name, stored in your browser (each browser keeps its own name)
- Live exchange status indicators: NYSE, NASDAQ, LSE, TSE, DAX, SIX, Crypto
- Exchange calendars respect each exchange's time zone, holidays, early closes and lunch breaks; hover a dot to see the next open or close
- VIX fear index gauge with color-coded risk levels (Low / Moderate / High)

**Technical Analysis**
- Per-ticker summary: RSI 14, MACD Diff, EMA 20/50/200, ATR 14, BB Width, Trend
- Always uses 2 years of daily prices, independent of the chart period, so values don't change when you switch periods
- Indicators that need more history than a stock has (e.g. EMA 200 for recent IPOs) show `n/a`
- Tickers without price data are listed in a warning instead of showing empty rows; detail metrics for any selected ticker
- Built on the `ta` library with full OHLCV data from yfinance

**Sector Performance**
- ETF-based sector heatmap (treemap) using SPDR sector ETFs (XLK, XLV, XLF, ...)
- Covers the 11 sectors of the S&P 500 (US companies)
- Selectable time periods: 1 week, 1 month, 6 months, 1 year, 5 years
- Click any sector to open a popup with the Top 10 companies by market cap
- Shows daily change (%) and market cap per company

---

## Tech Stack

| Library | Purpose |
|---|---|
| `streamlit` | UI framework |
| `yfinance` | Market data (stocks, ETFs, VIX) |
| `exchange-calendars` | Trading hours, holidays and lunch breaks per exchange |
| `plotly` / `plotly.express` | Charts (line, treemap, gauge) |
| `pandas` | Data handling and transformation |
| `ta` | Technical analysis indicators |
| `zoneinfo` | Timezone-aware market hours |

---

## Project Structure

```
├── dashboard.py          # Main app entry point
├── config.py             # Constants (thresholds, TTLs, maps)
├── stocks.py             # Ticker lists, sector ETFs, Top 10 per sector
├── data_utils.py         # Data loading, caching, normalization, helpers
├── sectors.py            # Sector performance + Top 10 popup dialog
├── technical_analysis.py # TA indicators and summary per ticker
├── vix.py                # VIX gauge widget
├── time_logic.py         # Greeting logic and market open/close checks
├── styles.py             # Custom CSS injection
├── browser_storage.py    # Keeps the user name in the browser (localStorage)
├── tests/
│   ├── conftest.py       # Shared fixtures; blocks Yahoo Finance in tests
│   ├── fixtures/         # Sample market data (CSV)
│   └── test_*.py         # Test modules
├── .github/workflows/
│   └── tests.yml         # Runs the tests on every push and pull request
├── pyproject.toml        # Project metadata, dependencies, pytest config
└── uv.lock               # Locked dependency versions
```

---
## Getting Started

### Prerequisites
* [uv](https://docs.astral.sh/uv/) installed (it also installs Python 3.11+ if needed)
* Git installed ([git-scm.com](https://git-scm.com/))

### Installation & Setup
```bash
git clone https://github.com/davmorai/Stock-Performance-Dashboard.git
cd Stock-Performance-Dashboard
uv sync
uv run streamlit run dashboard.py
```

---

## Testing

Tests use [pytest](https://docs.pytest.org) and run completely offline: Yahoo Finance is blocked in all tests, market data comes from the CSV files in `tests/fixtures/`.

```bash
uv run pytest                                      # run all tests
uv run pytest --cov --cov-report=term-missing      # with coverage report
```

GitHub Actions runs the same tests on every push to `main` and on every pull request.

### Tested areas

| Area | Test file | What is tested |
|---|---|---|
| Data cleaning | `test_data_utils.py` | Normalization, empty columns, leading gaps, delisted tickers, market cap formatting, price loading (mocked) |
| Technical analysis | `test_technical_analysis.py` | Indicators plausible, fixed 2-year window, `n/a` for too little history (30 / 60 / 250 rows), tickers without data left out and listed, yfinance column handling |
| Time logic | `test_time_logic.py` | Greeting boundaries, configured time zone, no time values frozen at import, market status incl. holidays, early closes, Tokyo lunch break and DST gap weeks, next open/close |
| Sector performance | `test_sectors.py` | One row per sector, performance calculation, missing ETF |
| Sector lists | `test_stocks.py` | No ticker in more than one sector, ten tickers per sector |
| User name | `test_user_name.py` | Name from the browser, default name, placeholder while loading, HTML escaping, saving, 30-character limit |
| Dashboard | `test_dashboard.py` | Smoke test: the whole app renders without errors (mocked data); greeting and date update on rerun; exchange tooltips; TA table unchanged when the chart period changes; warning for tickers without data; ticker selection for details |

### Latest run

| Date | Tests | Passed | Failed | Coverage |
|---|---|---|---|---|
| 2026-12-28 | 94 | 94 | 0 | 86 % |

---

## Configuration

All tuneable constants live in `config.py`:

| Constant | Description |
|---|---|
| `DEFAULT_NAME` | Name shown until the user saves one (default: "Visitor") |
| `MAX_NAME_LENGTH` | Maximum length of the user name (default: 30) |
| `LOCAL_TIMEZONE` | Time zone for date, greeting and market status |
| `EXCHANGES` | Display name → `exchange_calendars` code per exchange |
| `TA_PERIOD` | Price history loaded for technical analysis (default: 2 years) |
| `TA_MIN_ROWS` | Minimum trading days per indicator before a value is shown |
| `VIX_LOW_THRESHOLD` | VIX below this → green (low fear) |
| `VIX_MODERATE_THRESHOLD` | VIX below this → yellow (moderate) |
| `CACHE_TTL_PRICES` | Price data cache duration (default: 6h) |
| `CACHE_TTL_SECTOR` | Sector data cache duration (default: 1h) |
| `HORIZON_MAP` | Display name → yfinance period mapping |
| `DEFAULT_HORIZON` | Period selected on start |
| `SECTOR_PERIOD_MAP` | Display name → days mapping for sector view |
| `DEFAULT_SECTOR_PERIOD` | Sector period selected on start |

---

## Roadmap

- [ ] Performance & Caching Optimization: Implement asynchronous/parallel data fetching and refine cache invalidation to prevent slow initial loads
- [ ] Unit tests for edge cases around stock splits / reverse splits
- [ ] News feed with sentiment analysis or economic calendar
- [ ] Additional TA indicators and signal overlays
- [ ] Expand stock universe beyond US markets and overall Global Etf's

---

## License

MIT — see [LICENSE](LICENSE) for details.
