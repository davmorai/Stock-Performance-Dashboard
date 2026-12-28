# Data pipeline

All prices the app shows come from one local file, `data/prices.parquet` (not committed). This page describes its format, how it is updated, how splits are detected and how the optional snapshot on the `data` branch works.

- [Store format](#store-format)
- [Update on app start](#update-on-app-start)
- [Incremental update and split detection](#incremental-update-and-split-detection)
- [Snapshot with GitHub Actions](#snapshot-with-github-actions)
- [Command line](#command-line)
- [Limitations](#limitations)

## Store format

One row per ticker and trading day (long format), prices adjusted for splits and dividends:

| Column | Type | Example |
|---|---|---|
| `date` | date (no time zone) | `2026-12-24` |
| `ticker` | string | `AAPL`, `XLK`, `^VIX` |
| `open`, `high`, `low`, `close` | float | `254.31` |
| `volume` | float | `41237800` |

The store holds the selected stocks, the 11 sector ETFs and the VIX. It is read once per file version (cached by modification time) and written **atomically**: first to `prices.parquet.tmp`, then renamed, so a crash never leaves a half-written file.

## Update on app start

`data_utils.ensure_prices()` runs on every start and decides whether Yahoo Finance is needed at all.

```mermaid
flowchart TD
    start([App start or rerun]) --> empty{Local store<br/>exists?}
    empty -- no --> seed["Download snapshot from data branch<br/>(once per session, silent on failure)"]
    empty -- yes --> session
    seed --> session["Last completed trading day<br/>(NYSE calendar)"]
    session --> outdated{Tickers older than<br/>that day and not yet<br/>tried this session?}
    outdated -- no --> read
    outdated -- yes --> update["update_prices(outdated tickers)"]
    update --> ok{Yahoo<br/>reachable?}
    ok -- yes --> read
    ok -- no --> warn["Warning: showing stored data"] --> read
    read["Read from store:<br/>chart, technical analysis, sectors"] --> age(["Caption: Daily closing prices as of …"])
```

## Incremental update and split detection

`price_store.update_prices(tickers, up_to)` brings every ticker up to `up_to`, the last completed trading day.

```mermaid
flowchart TD
    t([For each ticker]) --> known{Already<br/>stored?}
    known -- no --> full["Full history<br/>(one request for all new tickers)"]
    known -- yes --> fresh{Last stored day<br/>≥ last trading day?}
    fresh -- yes --> skip["Up to date: no request"]
    fresh -- no --> recent["Fetch from the 5th-last stored day<br/>(one request per start date)"]
    recent --> compare{Overlapping closes<br/>differ > 0.5 %?}
    compare -- yes --> reload["Split or dividend adjustment:<br/>reload this ticker completely"]
    compare -- no --> append["Append the missing days"]
    full --> merge
    reload --> merge
    append --> merge["Drop unfinished days,<br/>deduplicate on date + ticker"]
    merge --> write[("Atomic write<br/>data/prices.parquet")]
```

- **Why the 5-day overlap?** After a split, Yahoo adjusts the *whole* past. Comparing a few stored days with fresh data detects that without downloading everything.
- **Why no unfinished days?** A trading day that is still running would change later; stored, it would look like a split on the next update.
- **Tolerance:** 0.5 % (`SPLIT_TOLERANCE`) ignores rounding differences.

## Snapshot with GitHub Actions

The workflow `.github/workflows/update-data.yml` keeps a ready-made store on the `data` branch, so a fresh clone does not have to download the full history from Yahoo.

```mermaid
flowchart LR
    trigger(["Run workflow<br/>(manual)"]) --> dl["Download last snapshot"]
    dl --> upd["update_prices --all"]
    upd --> pub["Force-push prices.parquet<br/>as a single commit to data"]
    pub --> sum["Run summary:<br/>tickers, rows, last day"]
    pub -.-> clone["Fresh clone:<br/>first app start merges it"]
```

- **Single commit:** the branch is force-pushed, so it never grows.
- **Merging, not replacing:** per ticker, the more recent history wins; tickers stored only locally (e.g. typed into the app) are kept.
- **Failures:** the run fails only if *nothing* could be updated; single tickers without data appear as warnings.

**Run it:** *Actions → Update price data → Run workflow*.

### Enable a daily run (optional)

Useful once the app is deployed, so the first visitor of the day does not wait. Add a `schedule` to the `on:` block in `.github/workflows/update-data.yml`:

```yaml
on:
  schedule:
    - cron: "30 22 * * 1-5"   # weekdays 22:30 UTC, after US market close
  workflow_dispatch:
```

Then update `test_update_data_runs_manually_only` in `tests/test_workflows.py`.

- GitHub Actions is free for public repositories on standard GitHub-hosted runners.
- In public repositories, GitHub disables scheduled workflows after 60 days without repository activity (with an e-mail beforehand). Re-enable under *Actions → Update price data → Enable workflow*.
- Pause without changing code: *Actions → Update price data → ⋯ → Disable workflow*.

## Command line

| Command | What it does |
|---|---|
| `uv run python -m pipeline.update_prices` | Stored tickers + default stocks, sector ETFs and VIX |
| `uv run python -m pipeline.update_prices --all` | Every ticker the app can show (stock list, Top 10 lists, ETFs, VIX) |
| `uv run python -m pipeline.update_prices --tickers AAPL MSFT` | Only the given tickers |
| `uv run python -m pipeline.download_store` | Merge the published snapshot into the local store |

`update_prices` exits with code 1 only if nothing could be updated, so a single delisted ticker does not break scheduled runs. To have fresh data before opening the app, schedule the update command with Windows Task Scheduler or cron.

## Limitations

- **No intraday prices:** the chart ends at the last completed trading day.
- **Live requests remain** for the VIX value and the sector popup (holdings, market caps, daily changes); both are cached.
- **Yahoo Finance** is an unofficial source: rate limits can occur, especially from cloud servers, and data is meant for personal use.
- **Delisted tickers** stay in the store and produce warnings on updates; they are not removed automatically.
