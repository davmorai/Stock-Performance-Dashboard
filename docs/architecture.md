# Architecture

This page explains how the dashboard is built: which module does what, what happens when the app starts, where data is cached and why things are designed the way they are.

- [Module overview](#module-overview)
- [What happens on app start](#what-happens-on-app-start)
- [Modules](#modules)
- [Caching](#caching)
- [Design decisions](#design-decisions)

## Module overview

The app has three layers: **UI** (Streamlit pages and widgets), **domain logic** (calculations without UI) and **data** (price store and external sources). Arrows point from the caller to the module it uses.

```mermaid
flowchart TD
    subgraph ui["UI layer"]
        dashboard["dashboard.py<br/>layout and wiring"]
        vix["vix.py<br/>VIX gauge"]
        sectors["sectors.py<br/>heatmap and Top 10 popup"]
        browser["browser_storage.py<br/>name in localStorage"]
        styles["styles.py<br/>CSS"]
    end

    subgraph domain["Domain logic"]
        ta["technical_analysis.py<br/>indicators"]
        time["time_logic.py<br/>greeting, exchange calendars"]
        data_utils["data_utils.py<br/>store access, cleaning"]
    end

    subgraph data["Data layer"]
        store["pipeline/price_store.py<br/>Parquet store"]
        download["pipeline/download_store.py<br/>snapshot merge"]
        parquet[("data/prices.parquet")]
    end

    config["config.py · stocks.py<br/>settings and ticker lists"]
    yahoo[("Yahoo Finance")]
    snapshot[("data branch")]

    dashboard --> vix & sectors & browser & styles
    dashboard --> ta & time & data_utils
    vix --> data_utils
    sectors --> data_utils
    ta --> data_utils
    data_utils --> store & download & time
    store --> parquet
    download --> parquet
    store -->|missing days| yahoo
    download -->|first start| snapshot
    vix -->|live value| yahoo
    sectors -->|holdings, market caps| yahoo
    dashboard -.-> config
```

`config.py` and `stocks.py` hold settings and ticker lists and are used by almost every module (dotted line, simplified).

## What happens on app start

Streamlit runs `dashboard.py` from top to bottom on every start and on every interaction (a *rerun*). Expensive work is avoided by caching and by updating the price store only when it is outdated.

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant App as dashboard.py
    participant Time as time_logic
    participant Data as data_utils
    participant Store as price_store
    participant Yahoo as Yahoo Finance

    User->>App: open page / interact
    App->>Time: get_now(), get_greeting(), get_market_status()
    App->>App: render header, name, VIX gauge
    App->>Data: ensure_prices(selected tickers + sector ETFs + VIX)
    alt no local store yet
        Data->>Data: seed_store_from_snapshot() (data branch)
    end
    Data->>Time: last_completed_session()
    alt some tickers older than the last trading day
        Data->>Store: update_prices(outdated tickers)
        Store->>Yahoo: only missing days (one request per start date)
        Yahoo-->>Store: daily prices
        Store-->>Data: UpdateResult
    end
    Data-->>App: PriceStatus (data age, warning)
    App->>Data: load_data() → normalized chart
    App->>App: technical analysis, sector heatmap (from the store)
    App-->>User: page with "Daily closing prices as of …"
```

Each outdated ticker is tried **at most once per session and trading day**, so an unreachable Yahoo Finance does not slow down every click.

## Modules

| Module | Responsibility | Key functions |
|---|---|---|
| `dashboard.py` | Page layout, widgets, wiring of all modules | — |
| `data_utils.py` | App-side access to the price store, update on start, cleaning and formatting | `ensure_prices`, `get_store`, `load_data`, `normalized_and_clean` |
| `technical_analysis.py` | Indicators on 2 years of daily data, `n/a` when history is too short | `compute_ta_indicators`, `build_ta_table` |
| `sectors.py` | Sector performance from the store, Top 10 popup with ETF holdings | `get_sector_performance`, `get_top_10_data`, `show_top_10_dialog` |
| `time_logic.py` | Current time, greeting, exchange status from calendars, last trading session | `get_now`, `get_market_status`, `get_next_change`, `last_completed_session` |
| `vix.py` | VIX gauge, live value with fallback to the stored close | `fetch_vix_value`, `render_vix_widget` |
| `browser_storage.py` | User name in the browser's localStorage (Streamlit custom component v2) | `browser_name` |
| `pipeline/price_store.py` | Parquet store: read, incremental update, split detection, atomic write | `update_prices`, `read_prices`, `read_ohlcv` |
| `pipeline/update_prices.py` | Command line update (`--all`, `--tickers`) | `main` |
| `pipeline/download_store.py` | Merge the published snapshot into the local store | `download_store`, `merge_snapshot` |
| `config.py` / `stocks.py` | Settings, ticker lists, sector ETFs | — |

## Caching

| What | Where | Lifetime | Why |
|---|---|---|---|
| Daily prices | `data/prices.parquet` | permanent, updated per trading day | Fast starts, offline mode, few Yahoo requests |
| Store in memory | `data_utils._load_store_cached` | until the file changes (keyed by modification time) | The file is read once per version, not on every rerun |
| Live VIX value | `vix.fetch_vix_value` | 10 minutes (failures too) | One request per 10 minutes instead of one per click |
| ETF top holdings | `sectors._fetch_top_holdings` | 1 day (failures are not cached) | Holdings rarely change; failures fall back to `stocks.py` |
| Market caps, daily changes | `sectors.get_market_caps`, `get_daily_changes` | 1 hour | Popup opens instantly on later clicks |
| Exchange calendars | `time_logic._get_calendar` | process lifetime | Building a calendar is slow |
| Update attempts | `st.session_state` | session | Each outdated ticker is tried once per session and trading day |

## Design decisions

| Decision | Reason | Trade-off |
|---|---|---|
| **Local Parquet store** instead of in-memory cache only | Restarts are fast, the app works offline, far fewer Yahoo requests | First start downloads the full history once |
| **Daily closes only** (unfinished days are not stored) | A stored intraday bar would change later and look like a split | No intraday prices in the chart |
| **Split detection** by re-fetching the last 5 stored days | Yahoo adjusts past prices after splits/dividends; comparing an overlap is cheap | One reload per affected ticker |
| **Exchange calendars** instead of fixed hours | Correct time zones, DST gaps, holidays, early closes, lunch breaks | Holiday data needs yearly library updates (Dependabot) |
| **Technical analysis on a fixed 2-year window** | Values must not change with the chart period; EMA 200 needs 200 days | Young stocks show `n/a` for some indicators |
| **Name in browser localStorage** via a custom component v2 | Each visitor keeps their own name; no file shared by all users; no extra package | Name is per browser, not per account |
| **ETF holdings from Yahoo** for the Top 10 popup | Always current, includes company names | Static lists in `stocks.py` remain as fallback |
| **Snapshot on a `data` branch** (single force-pushed commit) | Fast first start for fresh clones without growing the repository | Workflow runs manually by default |
