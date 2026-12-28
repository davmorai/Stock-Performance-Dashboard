# Testing

- [Strategy](#strategy)
- [Running the tests](#running-the-tests)
- [Test protocol](#test-protocol)
- [Tested areas](#tested-areas)
- [Writing new tests](#writing-new-tests)

## Strategy

```mermaid
flowchart LR
    subgraph unit["Unit tests"]
        u1["Calculations<br/>cleaning, indicators, periods"]
        u2["Price store<br/>FakeYahoo counts every request"]
        u3["Time logic<br/>fixed timestamps"]
    end
    subgraph app["App tests (Streamlit AppTest)"]
        a1["Whole dashboard<br/>with mocked data"]
        a2["Widgets: name, VIX,<br/>sector popup"]
    end
    subgraph config["Configuration tests"]
        c1["Workflows, Dependabot,<br/>ticker lists"]
    end
    guard{{"conftest.py:<br/>no network,<br/>temporary price store"}} --> unit & app & config
```

- **Completely offline:** `conftest.py` blocks yfinance and downloads from GitHub in every test. A test that reaches the network fails with a clear message.
- **Isolated:** each test gets its own empty, temporary price store; the real `data/prices.parquet` is never touched. Streamlit caches are cleared before and after each test.
- **Realistic fakes:** `FakeYahoo` serves made-up prices, can simulate splits and records every request, so tests assert *how many* requests were made.
- **Fixed time:** time-dependent code receives `now` as a parameter; tests use fixed timestamps (holidays, DST gap weeks, Tokyo lunch break).
- **Whole app:** Streamlit's `AppTest` runs `dashboard.py` with mocked data, including reruns and widget interactions.

Fixtures in `tests/fixtures/`: `stock_data.csv` (OHLCV of 7 stocks, Nov 2025 – May 2026) and `sector_close_30d.csv` (closes of the 11 sector ETFs).

## Running the tests

```bash
uv run pytest                                   # all tests
uv run pytest tests/test_price_store.py -v      # one file, with test names
uv run pytest -k "split or holiday" -v          # tests whose name matches
uv run pytest --cov --cov-report=term-missing   # with coverage
uv run ruff check . && uv run ruff format --check .   # what CI checks besides tests
```

## Test protocol

Every push to `main` and every pull request runs the [Tests workflow](../.github/workflows/tests.yml):

| Job | Checks |
|---|---|
| `lint` | `ruff check` (errors appear as annotations in the pull request) and `ruff format --check` |
| `test` | Full test suite with coverage |

The **test protocol** of each run is written by [`scripts/test_report.py`](../scripts/test_report.py) to the run's summary page: result, duration, passed/failed/skipped per test file and the coverage table. The raw reports (`junit.xml`, `coverage.xml`, `coverage.md`) are attached to the run as the artifact **test-reports** and kept for 90 days.

**Where to find it:** *Actions → Tests → select a run → Summary* (protocol) or *Artifacts → test-reports* (download).

To create the same protocol locally:

```bash
uv run pytest --junitxml=reports/junit.xml --cov --cov-report=markdown:reports/coverage.md
uv run python scripts/test_report.py reports/junit.xml reports/coverage.md
```

## Tested areas

| Area | Test file | What is tested |
|---|---|---|
| Data loading & cleaning | `test_data_utils.py` | Normalization, empty columns, leading gaps, delisted tickers, formatting, period start dates, loading from the store, update only when outdated, one attempt per session, offline warning |
| Price store | `test_price_store.py` | Full history for new tickers, only missing days, one request per start date, no request when up to date, deduplication, split detection (only the affected ticker is reloaded), tolerance, unfinished days, atomic write |
| Snapshot download | `test_download_store.py` | Merge per ticker (newer history wins, local-only tickers kept), file untouched if nothing is newer, network errors, first app start seeds once per session |
| Update CLI | `test_update_prices_cli.py` | Given tickers, `--all`, exit codes (partial failure ok), GitHub warning annotations |
| Technical analysis | `test_technical_analysis.py` | Indicators plausible, fixed 2-year window, `n/a` for too little history (30 / 60 / 250 rows), tickers without data |
| Time logic | `test_time_logic.py` | Greeting boundaries, time zones, no time values frozen at import, last completed trading session, market status incl. holidays, early closes, Tokyo lunch break, DST gap weeks, next open/close |
| Sectors | `test_sectors.py` | Sector performance from the store; Top 10 popup: ETF holdings (cached, fallback, failures not cached), market caps in parallel and cached, one batch download, offline behaviour |
| Sector lists | `test_stocks.py` | Ten unique tickers per sector, no ticker in two sectors |
| VIX | `test_vix.py` | Caching within the TTL (also failures), status boundaries, gauge bands follow `config.py`, fallback to the stored close |
| User name | `test_user_name.py` | Name from the browser, default, placeholder while loading, HTML escaping, saving, 30-character limit |
| Dashboard | `test_dashboard.py` | Whole app renders, greeting/date update on rerun, exchange tooltips, TA independent of the chart period, tickers without data, second start without Yahoo request, offline mode, data age, one VIX request across interactions |
| Workflows & config | `test_workflows.py` | Test workflow lints and reports, snapshot workflow (manual trigger, permissions, steps), same action versions, Dependabot ecosystems |
| Test protocol | `test_test_report.py` | Counting outcomes per file, failure marker, coverage section |

Not covered by automated tests: the GitHub Actions runs themselves and the look of the page in a real browser. Both are checked manually when they change (see [CONTRIBUTING.md](../CONTRIBUTING.md#pull-requests)).

## Writing new tests

- One behaviour per test, Arrange – Act – Assert, names like `test_<unit>_<scenario>_<expected>`
- Boundary cases with `@pytest.mark.parametrize` and readable `id`s
- Never call the network: use `stored_prices`, `stored_closes`, `synthetic_ohlcv`, `fake_yahoo` or a small fake class
- Time-dependent code gets `now` as a parameter instead of calling `datetime.now()` itself
- New settings in `config.py` belong in [configuration.md](configuration.md); new areas in the table above
