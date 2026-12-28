<div align="center">

# 📈 Stock Performance Dashboard

**Compare stocks, read market sentiment and explore sectors — in one Streamlit app that keeps its own price database.**

[![Tests](https://github.com/davmorai/Stock-Performance-Dashboard/actions/workflows/tests.yml/badge.svg)](https://github.com/davmorai/Stock-Performance-Dashboard/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)
[![uv](https://img.shields.io/badge/package%20manager-uv-DE5FE9)](https://docs.astral.sh/uv/)
[![Ruff](https://img.shields.io/badge/code%20style-ruff-D7FF64)](https://docs.astral.sh/ruff/)
![Version](https://img.shields.io/badge/version-1.0.0-blue)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

![Stock Performance Dashboard: performance chart, VIX gauge and market status](docs/images/overview.png)

</div>

## Contents

- [Overview](#overview)
- [Features](#features)
- [Screenshots](#screenshots)
- [How it works](#how-it-works)
- [Quickstart](#quickstart)
- [Usage](#usage)
- [Documentation](#documentation)
- [Testing](#testing)
- [Project structure](#project-structure)
- [Tech stack](#tech-stack)
- [Roadmap](#roadmap)
- [Contributing, changelog and license](#contributing-changelog-and-license)

## Overview

The dashboard compares the performance of any set of stocks, shows technical indicators, the VIX "fear index", which exchanges are open right now and how the 11 sectors of the S&P 500 are doing.

Prices come from Yahoo Finance but are kept in a **local price store** (a Parquet file). Only missing days are downloaded, splits are detected automatically and the app keeps working offline. All of it is covered by **180+ automated tests** that run on every pull request.

## Features

| Area | What you get |
|---|---|
| **Portfolio tracker** | Normalized performance chart (base = 1.0) for any tickers, periods from 5 days to max, best/worst performer, selection kept in the URL |
| **Market overview** | Open/closed status of NYSE, NASDAQ, LSE, TSE, DAX, SIX and crypto from real exchange calendars (time zones, holidays, early closes, lunch breaks), next open/close on hover, personal greeting stored in your browser |
| **VIX gauge** | Color-coded fear index (low / moderate / high), refreshed at most every 10 minutes, last stored close when offline |
| **Technical analysis** | RSI 14, MACD, EMA 20/50/200, ATR 14, Bollinger width and trend per ticker — always on 2 years of daily data, `n/a` where a stock is too young |
| **Sector heatmap** | Performance of the 11 SPDR sector ETFs over 1 week to 5 years; click a sector for its largest ETF holdings with weight, market cap and daily change |
| **Price store** | Incremental updates, split/dividend detection, atomic writes, offline mode, optional snapshot via GitHub Actions |

> Prices are **daily closes up to the last completed trading day** — no intraday prices.

## Screenshots

**Technical analysis** — RSI, MACD, EMAs, ATR and Bollinger Band width for every selected stock, based on 2 years of daily prices.

![Technical analysis table with indicator details](docs/images/technical-analysis.png)

**Sector heatmap** — performance of the 11 S&P 500 sectors; click a sector to see its largest companies.

![Sector performance heatmap of the S&P 500](docs/images/sectors.png)

## How it works

```mermaid
flowchart LR
    user([Browser]) --> app["dashboard.py<br/>Streamlit app"]
    app -->|reads| store[("data/prices.parquet<br/>local price store")]
    app -->|only missing days| yahoo[("Yahoo Finance")]
    yahoo --> store
    snapshot[("data branch<br/>price snapshot")] -.->|first start| store
    actions[["GitHub Actions<br/>update-data.yml"]] -->|manual run| snapshot
    app -->|"live, cached: VIX, sector holdings"| yahoo
```

On every start the app checks which tickers are older than the last completed trading day and fetches **only those days**. Charts, technical analysis and the sector heatmap read exclusively from the local store. Details and diagrams: [Architecture](docs/architecture.md) · [Data pipeline](docs/data-pipeline.md).

## Quickstart

**Prerequisites:** [uv](https://docs.astral.sh/uv/) (installs Python 3.11+ if needed) and [Git](https://git-scm.com/).

Install uv with the official installer, which also adds it to your `PATH`:

```powershell
# Windows (PowerShell)
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

```bash
# macOS / Linux
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Then clone and start the app:

```bash
git clone https://github.com/davmorai/Stock-Performance-Dashboard.git
cd Stock-Performance-Dashboard
uv sync
uv run streamlit run dashboard.py
```

The app opens at <http://localhost:8501>. The first start downloads the price history once (or the snapshot from the `data` branch, if published); later starts only fetch missing days.

> [!TIP]
> If your terminal says `uv` is not recognized (common after `pip install uv`), open a new terminal first. If that doesn't help, prefix the commands with `python -m`, e.g. `python -m uv sync` and `python -m uv run streamlit run dashboard.py`.
## Usage

| Task | Command |
|---|---|
| Start the app | `uv run streamlit run dashboard.py` |
| Update the price store | `uv run python -m pipeline.update_prices` (`--all` for every ticker, `--tickers AAPL MSFT` for specific ones) |
| Download the published snapshot | `uv run python -m pipeline.download_store` |
| Run the tests | `uv run pytest` |
| Lint and format | `uv run ruff check .` · `uv run ruff format .` |
| Measure the sector popup | `uv run python scripts/benchmark_top10.py` |
| Refresh the README screenshots | `uv run --with playwright python scripts/screenshots.py` |

## Documentation

| Document | Content |
|---|---|
| [Architecture](docs/architecture.md) | Modules, what happens on app start, caching, design decisions |
| [Data pipeline](docs/data-pipeline.md) | Price store, incremental updates, split detection, snapshot workflow, CLI |
| [Configuration](docs/configuration.md) | Every setting in `config.py` |
| [Testing](docs/testing.md) | Test strategy, how to run, test protocol in CI, tested areas |
| [Contributing](CONTRIBUTING.md) | Development workflow, conventions, releases |
| [Changelog](CHANGELOG.md) | All changes per version |

## Testing

Tests run completely **offline**: Yahoo Finance and GitHub downloads are blocked, market data comes from fixtures and fakes. Every push and pull request runs [ruff](https://docs.astral.sh/ruff/) and the full test suite; the **test protocol** (results per file and coverage) appears on the summary page of each [CI run](https://github.com/davmorai/Stock-Performance-Dashboard/actions/workflows/tests.yml) and is kept as a downloadable artifact for 90 days.

```bash
uv run pytest --cov --cov-report=term-missing
```

More in [docs/testing.md](docs/testing.md).

## Project structure

```text
├── dashboard.py              # Streamlit entry point: layout and wiring
├── config.py                 # All settings (see docs/configuration.md)
├── stocks.py                 # Ticker lists, sector ETFs, fallback Top 10 lists
├── data_utils.py             # Store access for the app, cleaning, formatting
├── technical_analysis.py     # Indicators and TA table
├── sectors.py                # Sector heatmap data and Top 10 popup
├── time_logic.py             # Greeting, exchange calendars, trading sessions
├── vix.py                    # VIX gauge
├── browser_storage.py        # User name in the browser (localStorage)
├── styles.py                 # Custom CSS
├── pipeline/
│   ├── price_store.py        # Parquet price store with incremental updates
│   ├── update_prices.py      # CLI: update the store
│   └── download_store.py     # CLI: merge the published snapshot
├── scripts/
│   ├── benchmark_top10.py    # Load time of the sector popup
│   ├── screenshots.py        # README screenshots from the running app
│   └── test_report.py        # Markdown test protocol for CI
├── tests/                    # pytest suite, fixtures and fakes
├── docs/                     # Architecture, pipeline, configuration, testing
├── .github/
│   ├── workflows/            # tests.yml (lint + tests), update-data.yml (snapshot)
│   └── dependabot.yml        # Weekly dependency updates
├── .streamlit/config.toml    # Theme
├── pyproject.toml            # Dependencies, pytest, coverage and ruff settings
└── uv.lock                   # Locked dependency versions
```

## Tech stack

| Library | Purpose |
|---|---|
| [Streamlit](https://streamlit.io) | UI framework, caching, custom components |
| [yfinance](https://github.com/ranaroussi/yfinance) | Market data from Yahoo Finance |
| [pandas](https://pandas.pydata.org) · [PyArrow](https://arrow.apache.org/docs/python/) | Data handling, Parquet price store |
| [Plotly](https://plotly.com/python/) | Line chart, treemap, gauge |
| [ta](https://github.com/bukosabino/ta) | Technical indicators |
| [exchange-calendars](https://github.com/gerrymanoim/exchange_calendars) | Trading hours, holidays and lunch breaks per exchange |
| [pytest](https://docs.pytest.org) · [Ruff](https://docs.astral.sh/ruff/) · [uv](https://docs.astral.sh/uv/) | Tests, linting/formatting, dependency management |

## Roadmap

- [ ] Show intraday prices for the current day (without storing them)
- [ ] News feed with sentiment analysis or an economic calendar
- [ ] Additional technical indicators and signal overlays on the chart
- [ ] Markets and sector ETFs beyond the US
- [ ] Deployment to Streamlit Community Cloud with a scheduled snapshot

## Contributing, changelog and license

- Development workflow and conventions: [CONTRIBUTING.md](CONTRIBUTING.md)
- Release history: [CHANGELOG.md](CHANGELOG.md)
- License: MIT — see [LICENSE](LICENSE)

> **Disclaimer:** Market data comes from Yahoo Finance via yfinance and is intended for personal, non-commercial use. This project is not financial advice.
