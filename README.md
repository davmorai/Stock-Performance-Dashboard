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
- Prices come from a local store that only fetches missing days: fast restarts, works offline, shows the data age
- Daily closing prices up to the last completed trading day (no intraday prices)

**Market Overview**
- Personalized greeting with editable name, stored in your browser (each browser keeps its own name)
- Live exchange status indicators: NYSE, NASDAQ, LSE, TSE, DAX, SIX, Crypto
- Exchange calendars respect each exchange's time zone, holidays, early closes and lunch breaks; hover a dot to see the next open or close
- VIX fear index gauge with color-coded risk levels (Low / Moderate / High); live value refreshed at most every 10 minutes, last stored close when Yahoo is unreachable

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
- Click any sector to open a popup with the largest holdings of its ETF, loaded automatically (stored list as fallback)
- Shows ETF weight, market cap and daily change (%) per company

---

## Tech Stack

| Library | Purpose |
|---|---|
| `streamlit` | UI framework |
| `yfinance` | Market data (stocks, ETFs, VIX) |
| `pyarrow` | Parquet file for the local price store |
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
├── stocks.py             # Ticker lists, sector ETFs, fallback Top 10 per sector
├── data_utils.py         # Data loading, caching, normalization, helpers
├── sectors.py            # Sector performance + Top 10 popup dialog
├── technical_analysis.py # TA indicators and summary per ticker
├── vix.py                # VIX gauge widget
├── time_logic.py         # Greeting logic and market open/close checks
├── styles.py             # Custom CSS injection
├── browser_storage.py    # Keeps the user name in the browser (localStorage)
├── pipeline/
│   ├── price_store.py    # Local price store (Parquet) with incremental updates
│   ├── update_prices.py  # CLI: uv run python -m pipeline.update_prices
│   └── download_store.py # Downloads the price snapshot from the data branch
├── tests/
│   ├── conftest.py       # Shared fixtures; blocks Yahoo Finance in tests
│   ├── fixtures/         # Sample market data (CSV)
│   └── test_*.py         # Test modules
├── .github/workflows/
│   ├── tests.yml         # Runs the tests on every push and pull request
│   └── update-data.yml   # Price update (manual), published to the data branch
├── pyproject.toml        # Project metadata, dependencies, pytest config
├── scripts/
│   └── benchmark_top10.py # Measures the load time of the Top 10 popup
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

The first start takes longer: it downloads the full price history of the selected stocks and the sector ETFs once. After that, only missing days are fetched.

---

## Data Pipeline

Daily prices are kept in a local file, `data/prices.parquet` (not committed). Price chart, sector heatmap and technical analysis read only from this file. On start, the app updates it if it is older than the last completed trading day; without internet it keeps working with the stored data and shows the data age. Updates fetch as little as possible from Yahoo Finance:

- **New tickers:** full history once
- **Known tickers:** only the missing days, plus the last 5 stored days to detect splits and dividend adjustments
- **Split or dividend detected** (stored closes differ by more than 0.5 %): that ticker is reloaded completely
- Unfinished trading days are not stored, so the app shows **daily closing prices up to the last completed trading day**, no intraday prices
- The file is written atomically (temp file + rename)

Update manually or from a scheduled job:

```bash
uv run python -m pipeline.update_prices                    # stored tickers + defaults (stocks, sector ETFs, VIX)
uv run python -m pipeline.update_prices --tickers AAPL MSFT
uv run python -m pipeline.update_prices --all              # every ticker the app can show
```

### Price snapshot with GitHub Actions

The workflow `.github/workflows/update-data.yml` loads the last snapshot, updates all tickers the app can show and publishes `prices.parquet` as a single commit on the `data` branch (force-pushed, so the branch never grows). It runs **manually**: **Actions → Update price data → Run workflow**.

- **First app start:** without a local store, the app downloads this snapshot (one file, a few seconds) instead of the full history from Yahoo, then fetches only the missing days. Manually: `uv run python -m pipeline.download_store`. The snapshot is merged per ticker: newer local data and tickers only stored locally (e.g. typed into the app) are kept
- **Failures:** the run fails only if nothing could be updated (e.g. Yahoo unreachable); single tickers without data show up as warnings in the run summary
- **Locally always current:** the app updates on every start anyway. To have fresh data before opening it, schedule `uv run python -m pipeline.update_prices` with Windows Task Scheduler or cron

#### Enable a daily run (optional)

Useful once the app is deployed, so the first visitor of the day does not wait for the update. Add a `schedule` to the `on:` block in `.github/workflows/update-data.yml`:

```yaml
on:
  schedule:
    - cron: "30 22 * * 1-5"   # weekdays 22:30 UTC, after US market close
  workflow_dispatch:
```

- GitHub Actions is free for public repositories on standard GitHub-hosted runners
- In public repositories, GitHub disables scheduled workflows after 60 days without repository activity (with an e-mail beforehand). Re-enable under **Actions → Update price data → Enable workflow**
- To pause without changing code: **Actions → Update price data → ⋯ → Disable workflow**
- Update `test_update_data_runs_manually_only` in `tests/test_workflows.py` accordingly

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
| Data cleaning & loading | `test_data_utils.py` | Normalization, empty columns, leading gaps, delisted tickers, market cap formatting, period start dates, loading from the store, update only when outdated, one attempt per session, offline warning |
| Technical analysis | `test_technical_analysis.py` | Indicators plausible, fixed 2-year window, `n/a` for too little history (30 / 60 / 250 rows), tickers without data left out and listed, yfinance column handling |
| Time logic | `test_time_logic.py` | Greeting boundaries, configured time zone, no time values frozen at import, last completed trading session, market status incl. holidays, early closes, Tokyo lunch break and DST gap weeks, next open/close |
| Sector performance | `test_sectors.py` | One row per sector, performance over the period (from the store), missing ETF, empty store; Top 10 popup: holdings from the ETF (cached, fallback to stored list), market caps in parallel and cached (no deprecated `fast_info`), one batch download for daily changes |
| Sector lists | `test_stocks.py` | No ticker in more than one sector, ten tickers per sector |
| Price store | `test_price_store.py` | New tickers, only missing days fetched, one request per start date, no request when up to date, deduplication, split detection (only affected ticker reloaded), unfinished day not stored, atomic write |
| Update CLI | `test_update_prices_cli.py` | Given tickers, `--all`, exit codes (partial failure ok), GitHub warning annotations |
| Snapshot download | `test_download_store.py` | Snapshot merged per ticker (newer history wins, local-only tickers kept), file untouched if nothing is newer, network error keeps store, first app start seeds once per session |
| Workflows | `test_workflows.py` | Manual trigger only, write permission, update and publish steps, same action versions as the test workflow |
| VIX | `test_vix.py` | Value cached within the TTL (also failures), status boundaries, gauge bands follow `config.py`, fallback to last stored close |
| User name | `test_user_name.py` | Name from the browser, default name, placeholder while loading, HTML escaping, saving, 30-character limit |
| Dashboard | `test_dashboard.py` | Smoke test: the whole app renders without errors (mocked data); greeting and date update on rerun; exchange tooltips; TA table unchanged when the chart period changes; warning for tickers without data; ticker selection for details; second start without Yahoo request; works offline with stored data; data age ("Daily closing prices as of …"); one VIX request across several interactions |

### Latest run

| Date | Tests | Passed | Failed | Coverage |
|---|---|---|---|---|
| 2026-12-28 | 177 | 177 | 0 | 95 % |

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
| `VIX_LOW_THRESHOLD` | VIX below this → green (low fear); also the end of the green gauge band |
| `VIX_MODERATE_THRESHOLD` | VIX below this → yellow (moderate); also the end of the yellow gauge band |
| `VIX_BAND_LOW` / `_MODERATE` / `_HIGH` | Background colors of the gauge bands |
| `DATA_BRANCH_URL` | Price snapshot published by GitHub Actions (downloaded on first start) |
| `PRICE_STORE_PATH` | Location of the local price store (default: `data/prices.parquet`) |
| `SPLIT_CHECK_DAYS` | Stored days re-fetched on each update to detect adjustments (default: 5) |
| `SPLIT_TOLERANCE` | Close difference that triggers a full reload (default: 0.5 %) |
| `CACHE_TTL_VIX` | How long the live VIX value is reused (default: 10 min) |
| `CACHE_TTL_HOLDINGS` | How long ETF top holdings and company names are reused (default: 1 day) |
| `TOP_10_WORKERS` | Parallel requests for market caps in the sector popup (default: 5) |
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
